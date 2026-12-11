from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Airport(models.Model):
    code = models.CharField("IATA code", max_length=3, unique=True)
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80)
    country = models.CharField(max_length=60, default="Kenya")

    class Meta:
        ordering = ["city"]

    def __str__(self):
        return f"{self.city} ({self.code})"


class Flight(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        DELAYED = "DELAYED", "Delayed"
        DEPARTED = "DEPARTED", "Departed"
        CANCELLED = "CANCELLED", "Cancelled"

    flight_number = models.CharField(max_length=10)
    origin = models.ForeignKey(Airport, on_delete=models.PROTECT, related_name="departures")
    destination = models.ForeignKey(Airport, on_delete=models.PROTECT, related_name="arrivals")
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    aircraft = models.CharField(max_length=60, default="Dash 8 Q400")
    economy_price = models.DecimalField("Economy price (KES)", max_digits=10, decimal_places=2)
    business_price = models.DecimalField("Business price (KES)", max_digits=10, decimal_places=2)
    seats_total = models.PositiveIntegerField(default=76)
    seats_available = models.PositiveIntegerField(default=76)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        ordering = ["departure_time"]
        indexes = [models.Index(fields=["origin", "destination", "departure_time"])]
        constraints = [
            models.UniqueConstraint(fields=["flight_number", "departure_time"], name="unique_flight_per_departure"),
        ]

    def __str__(self):
        return f"{self.flight_number} {self.origin.code}→{self.destination.code} {self.departure_time:%d %b %H:%M}"

    def clean(self):
        if self.origin_id and self.origin_id == self.destination_id:
            raise ValidationError("Origin and destination must be different.")
        if self.departure_time and self.arrival_time and self.arrival_time <= self.departure_time:
            raise ValidationError("Arrival must be after departure.")
        if self.seats_available > self.seats_total:
            raise ValidationError("Available seats cannot exceed total seats.")

    @property
    def duration_minutes(self):
        return int((self.arrival_time - self.departure_time).total_seconds() // 60)

    @property
    def duration_display(self):
        h, m = divmod(self.duration_minutes, 60)
        return f"{h}h {m:02d}m" if h else f"{m}m"

    @property
    def is_bookable(self):
        return (
            self.status in (self.Status.SCHEDULED, self.Status.DELAYED)
            and self.seats_available > 0
            and self.departure_time > timezone.now()
        )

    def price_for(self, cabin):
        return self.business_price if cabin == "BUSINESS" else self.economy_price
