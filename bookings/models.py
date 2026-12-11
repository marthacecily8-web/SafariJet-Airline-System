import secrets
import string

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_reference():
    alphabet = string.ascii_uppercase + string.digits
    return "SJ" + "".join(secrets.choice(alphabet) for _ in range(6))


class Booking(models.Model):
    class Cabin(models.TextChoices):
        ECONOMY = "ECONOMY", "Economy"
        BUSINESS = "BUSINESS", "Business"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Awaiting payment"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"

    reference = models.CharField(max_length=10, unique=True, default=generate_reference, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings")
    flight = models.ForeignKey("flights.Flight", on_delete=models.PROTECT, related_name="bookings")
    cabin = models.CharField(max_length=10, choices=Cabin.choices, default=Cabin.ECONOMY)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    contact_phone = models.CharField(max_length=15)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} - {self.user}"

    @property
    def passenger_count(self):
        return self.passengers.count()

    @property
    def can_pay(self):
        return self.status == self.Status.PENDING and self.flight.departure_time > timezone.now()

    @property
    def can_cancel(self):
        return self.status != self.Status.CANCELLED and self.flight.departure_time > timezone.now()


class Passenger(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="passengers")
    full_name = models.CharField(max_length=120)
    id_number = models.CharField("National ID / Passport", max_length=30)
    seat = models.CharField(max_length=4, blank=True)

    def __str__(self):
        return self.full_name
