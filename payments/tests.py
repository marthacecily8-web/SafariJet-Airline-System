from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from bookings.models import Booking
from bookings.services import cancel_booking, create_booking
from flights.models import Airport, Flight
from payments import services
from payments.mpesa import normalize_phone

SIM = {"SIMULATE": True, "ENV": "sandbox", "CONSUMER_KEY": "", "CONSUMER_SECRET": "", "SHORTCODE": "174379",
       "PASSKEY": "x", "TRANSACTION_TYPE": "CustomerPayBillOnline", "CALLBACK_BASE_URL": "http://t", "CALLBACK_SECRET": "s3cret"}


def make_flight(seats=10):
    a = Airport.objects.create(code="NBO", name="JKIA", city="Nairobi")
    b = Airport.objects.create(code="MBA", name="Moi", city="Mombasa")
    dep = timezone.now() + timedelta(days=3)
    return Flight.objects.create(
        flight_number="SJ100", origin=a, destination=b, departure_time=dep, arrival_time=dep + timedelta(hours=1),
        economy_price=Decimal("6500"), business_price=Decimal("14000"), seats_total=seats, seats_available=seats,
    )


class PhoneTests(TestCase):
    def test_formats(self):
        for raw in ["0712345678", "+254712345678", "254712345678", "712345678", "0712 345 678"]:
            self.assertEqual(normalize_phone(raw), "254712345678")
        self.assertEqual(normalize_phone("0112345678"), "254112345678")

    def test_invalid(self):
        for raw in ["", "12345", "0812345678", "abc"]:
            with self.assertRaises(ValueError):
                normalize_phone(raw)


@override_settings(MPESA=SIM)
class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("amina", "a@x.com", "pass12345")
        self.flight = make_flight()
        self.booking = create_booking(
            user=self.user, flight_id=self.flight.pk, cabin="ECONOMY", contact_phone="254712345678",
            passengers=[{"full_name": "Amina W", "id_number": "1"}, {"full_name": "Brian O", "id_number": "2"}],
        )

    def test_booking_reserves_seats_and_prices(self):
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 8)
        self.assertEqual(self.booking.total_amount, Decimal("13000"))

    def test_cancel_releases_seats(self):
        cancel_booking(self.booking)
        self.flight.refresh_from_db()
        self.assertEqual(self.flight.seats_available, 10)

    def test_callback_success_confirms_booking(self):
        payment = services.initiate_payment(self.booking, "0712345678")
        payload = {"Body": {"stkCallback": {
            "MerchantRequestID": "m", "CheckoutRequestID": payment.checkout_request_id, "ResultCode": 0,
            "ResultDesc": "ok", "CallbackMetadata": {"Item": [
                {"Name": "Amount", "Value": 13000}, {"Name": "MpesaReceiptNumber", "Value": "QWE123RTY"}]}}}}
        c = APIClient()
        r = c.post(reverse("api-mpesa-callback", args=["s3cret"]), payload, format="json")
        self.assertEqual(r.status_code, 200)
        payment.refresh_from_db(); self.booking.refresh_from_db()
        self.assertEqual(payment.status, "SUCCESS")
        self.assertEqual(payment.mpesa_receipt, "QWE123RTY")
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)

    def test_callback_wrong_secret_rejected(self):
        r = APIClient().post(reverse("api-mpesa-callback", args=["nope"]), {}, format="json")
        self.assertEqual(r.status_code, 403)

    def test_callback_cancelled_by_user(self):
        payment = services.initiate_payment(self.booking, "0712345678")
        services.handle_callback({"Body": {"stkCallback": {
            "CheckoutRequestID": payment.checkout_request_id, "ResultCode": 1032, "ResultDesc": "Request cancelled by user"}}})
        payment.refresh_from_db()
        self.assertEqual(payment.status, "CANCELLED")
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.PENDING)

    def test_api_stk_push_and_status_simulated(self):
        c = APIClient(); c.force_authenticate(self.user)
        r = c.post(reverse("api-stk-push"), {"booking_reference": self.booking.reference, "phone": "0712345678"}, format="json")
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.data["status"], "PENDING")
        Payment = services.Payment
        Payment.objects.filter(pk=r.data["id"]).update(created_at=timezone.now() - timedelta(seconds=30))
        r2 = c.get(reverse("api-payment-status", args=[r.data["id"]]))
        self.assertEqual(r2.data["status"], "SUCCESS")

    def test_cannot_pay_someone_elses_booking(self):
        other = User.objects.create_user("eve", "e@x.com", "pass12345")
        c = APIClient(); c.force_authenticate(other)
        r = c.post(reverse("api-stk-push"), {"booking_reference": self.booking.reference, "phone": "0712345678"}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_overbooking_blocked(self):
        c = APIClient(); c.force_authenticate(self.user)
        pax = [{"full_name": f"P{i}", "id_number": str(i)} for i in range(9)]
        r = c.post(reverse("booking-list"), {"flight": self.flight.pk, "contact_phone": "0712345678", "passengers": pax}, format="json")
        self.assertEqual(r.status_code, 400)  # only 8 seats left


class PageSmokeTests(TestCase):
    def setUp(self):
        self.flight = make_flight()
        self.user = User.objects.create_user("amina", "a@x.com", "pass12345", first_name="Amina")

    def test_public_pages(self):
        for name, args in [("flights:home", []), ("flights:search", []), ("flights:detail", [self.flight.pk]),
                           ("accounts:login", []), ("accounts:register", [])]:
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)

    def test_booking_requires_login(self):
        r = self.client.get(reverse("bookings:book", args=[self.flight.pk]))
        self.assertEqual(r.status_code, 302)

    def test_full_web_booking(self):
        self.client.login(username="amina", password="pass12345")
        r = self.client.post(reverse("bookings:book", args=[self.flight.pk]), {
            "cabin": "ECONOMY", "contact_phone": "0712345678", "full_name": ["Amina W"], "id_number": ["123"]})
        booking = Booking.objects.get()
        self.assertRedirects(r, reverse("payments:pay", args=[booking.reference]))
        self.assertEqual(self.client.get(reverse("payments:pay", args=[booking.reference])).status_code, 200)

    def test_flight_search_api(self):
        r = self.client.get("/api/flights/?origin=NBO&destination=MBA")
        self.assertEqual(r.json()["count"], 1)
        r = self.client.get("/api/flights/?origin=MBA")
        self.assertEqual(r.json()["count"], 0)
