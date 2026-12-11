"""Payment orchestration: start an STK push, process the callback, reconcile status."""
import logging
from datetime import timedelta
from math import ceil
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from bookings.models import Booking

from .models import Payment
from .mpesa import MpesaClient, MpesaError, normalize_phone

logger = logging.getLogger(__name__)

SIMULATED_DELAY_SECONDS = 6


class PaymentError(Exception):
    pass


def initiate_payment(booking, phone):
    if booking.status == Booking.Status.CONFIRMED:
        raise PaymentError("This booking is already paid.")
    if booking.status == Booking.Status.CANCELLED:
        raise PaymentError("This booking was cancelled.")
    try:
        msisdn = normalize_phone(phone)
    except ValueError:
        raise PaymentError("Enter a valid Safaricom number, e.g. 0712345678.")

    # Re-use a very recent pending request instead of spamming the customer's phone.
    recent = booking.payments.filter(
        status=Payment.Status.PENDING, phone=msisdn, created_at__gt=timezone.now() - timedelta(seconds=45)
    ).first()
    if recent:
        return recent

    payment = Payment.objects.create(booking=booking, phone=msisdn, amount=ceil(booking.total_amount))

    if settings.MPESA["SIMULATE"]:
        payment.checkout_request_id = f"SIM-{uuid4().hex[:14]}"
        payment.merchant_request_id = f"SIM-{uuid4().hex[:10]}"
        payment.save(update_fields=["checkout_request_id", "merchant_request_id", "updated_at"])
        return payment

    try:
        data = MpesaClient().stk_push(
            phone=msisdn, amount=payment.amount, account_reference=booking.reference, description="SafariJet"
        )
    except MpesaError as exc:
        payment.status = Payment.Status.FAILED
        payment.result_desc = str(exc)[:255]
        payment.save(update_fields=["status", "result_desc", "updated_at"])
        raise PaymentError(str(exc))

    payment.merchant_request_id = data.get("MerchantRequestID", "")
    payment.checkout_request_id = data.get("CheckoutRequestID", "")
    payment.save(update_fields=["merchant_request_id", "checkout_request_id", "updated_at"])
    return payment


@transaction.atomic
def mark_success(payment_id, receipt="", result_desc="The service request is processed successfully."):
    payment = Payment.objects.select_for_update().select_related("booking").get(pk=payment_id)
    if receipt:
        payment.mpesa_receipt = receipt
    if payment.status != Payment.Status.SUCCESS:
        payment.status = Payment.Status.SUCCESS
        payment.result_code = 0
        payment.result_desc = result_desc[:255]
    payment.save()
    booking = payment.booking
    if booking.status == Booking.Status.PENDING:
        booking.status = Booking.Status.CONFIRMED
        booking.save(update_fields=["status", "updated_at"])
    return payment


@transaction.atomic
def mark_failed(payment_id, result_code, result_desc):
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    if payment.status == Payment.Status.SUCCESS:
        return payment  # never downgrade a successful payment
    payment.status = Payment.Status.CANCELLED if result_code == 1032 else Payment.Status.FAILED
    payment.result_code = result_code
    payment.result_desc = (result_desc or "")[:255]
    payment.save()
    return payment


def handle_callback(payload):
    """Process the JSON Safaricom POSTs to our callback URL. Returns the Payment or None."""
    try:
        cb = payload["Body"]["stkCallback"]
        checkout_id = cb["CheckoutRequestID"]
        code = int(cb["ResultCode"])
    except (KeyError, TypeError, ValueError):
        logger.warning("Malformed M-Pesa callback: %s", payload)
        return None

    payment = Payment.objects.filter(checkout_request_id=checkout_id).first()
    if not payment:
        logger.warning("Callback for unknown CheckoutRequestID %s", checkout_id)
        return None

    if code == 0:
        items = {i.get("Name"): i.get("Value") for i in cb.get("CallbackMetadata", {}).get("Item", [])}
        return mark_success(payment.pk, receipt=str(items.get("MpesaReceiptNumber", "")), result_desc=cb.get("ResultDesc", ""))
    return mark_failed(payment.pk, code, cb.get("ResultDesc", "Payment failed."))


def refresh_status(payment):
    """Called while the browser polls. Handles simulation and falls back to the STK Query API
    when the callback hasn't reached us (e.g. on localhost)."""
    if payment.status != Payment.Status.PENDING:
        return payment

    age = (timezone.now() - payment.created_at).total_seconds()

    if payment.is_simulated:
        if age >= SIMULATED_DELAY_SECONDS:
            return mark_success(payment.pk, receipt=f"SIM{uuid4().hex[:8].upper()}")
        return payment

    if age > 15 and payment.checkout_request_id and cache.add(f"mpesa-query-{payment.pk}", 1, 10):
        try:
            data = MpesaClient().stk_query(payment.checkout_request_id)
        except MpesaError:
            return payment
        if "ResultCode" in data:
            code = int(data["ResultCode"])
            if code == 0:
                return mark_success(payment.pk, result_desc=data.get("ResultDesc", ""))
            return mark_failed(payment.pk, code, data.get("ResultDesc", "Payment failed."))
    payment.refresh_from_db()
    return payment
