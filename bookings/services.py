"""Business logic for creating and cancelling bookings (seat inventory is handled atomically)."""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from flights.models import Flight

from .models import Booking, Passenger

MAX_PASSENGERS = 9


class BookingError(Exception):
    pass


@transaction.atomic
def create_booking(*, user, flight_id, cabin, passengers, contact_phone):
    """passengers: list of dicts with full_name and id_number."""
    if not passengers:
        raise BookingError("Add at least one passenger.")
    if len(passengers) > MAX_PASSENGERS:
        raise BookingError(f"You can book at most {MAX_PASSENGERS} passengers at a time.")
    if cabin not in Booking.Cabin.values:
        raise BookingError("Invalid cabin class.")

    flight = Flight.objects.select_for_update().get(pk=flight_id)
    if not flight.is_bookable:
        raise BookingError("This flight is no longer available for booking.")
    if flight.seats_available < len(passengers):
        raise BookingError(f"Only {flight.seats_available} seat(s) left on this flight.")

    total = flight.price_for(cabin) * Decimal(len(passengers))
    booking = Booking.objects.create(
        user=user, flight=flight, cabin=cabin, contact_phone=contact_phone, total_amount=total
    )
    Passenger.objects.bulk_create(
        Passenger(booking=booking, full_name=p["full_name"].strip(), id_number=p["id_number"].strip())
        for p in passengers
    )
    flight.seats_available -= len(passengers)
    flight.save(update_fields=["seats_available"])
    return booking


@transaction.atomic
def cancel_booking(booking):
    booking = Booking.objects.select_for_update().select_related("flight").get(pk=booking.pk)
    if booking.status == Booking.Status.CANCELLED:
        return booking
    if booking.flight.departure_time <= timezone.now():
        raise BookingError("This flight has already departed.")
    flight = Flight.objects.select_for_update().get(pk=booking.flight_id)
    flight.seats_available = min(flight.seats_total, flight.seats_available + booking.passengers.count())
    flight.save(update_fields=["seats_available"])
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])
    return booking


def expire_unpaid_bookings(minutes=None):
    """Cancel unpaid bookings older than the payment window and release their seats."""
    minutes = minutes or settings.BOOKING_PAYMENT_WINDOW_MINUTES
    cutoff = timezone.now() - timedelta(minutes=minutes)
    stale = Booking.objects.filter(status=Booking.Status.PENDING, created_at__lt=cutoff)
    count = 0
    for booking in stale:
        try:
            cancel_booking(booking)
            count += 1
        except BookingError:
            continue
    return count
