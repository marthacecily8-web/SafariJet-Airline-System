from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from flights.models import Flight

from .forms import BookingForm
from .models import Booking
from .services import MAX_PASSENGERS, BookingError, cancel_booking, create_booking


def _parse_passengers(post):
    names = post.getlist("full_name")
    ids = post.getlist("id_number")
    rows, errors = [], []
    for i, (name, id_no) in enumerate(zip(names, ids), start=1):
        name, id_no = name.strip(), id_no.strip()
        if not name or not id_no:
            errors.append(f"Passenger {i}: name and ID/passport number are required.")
        rows.append({"full_name": name, "id_number": id_no})
    return rows, errors


@login_required
def book_flight(request, flight_id):
    flight = get_object_or_404(Flight.objects.select_related("origin", "destination"), pk=flight_id)
    if not flight.is_bookable:
        messages.error(request, "Sorry, this flight can't be booked any more.")
        return redirect("flights:search")

    initial = {"cabin": request.GET.get("cabin", "ECONOMY").upper(), "contact_phone": ""}
    try:
        n = max(1, min(MAX_PASSENGERS, int(request.GET.get("passengers", 1))))
    except ValueError:
        n = 1
    passengers = [{"full_name": "", "id_number": ""} for _ in range(n)]
    if request.user.first_name and n:
        passengers[0]["full_name"] = request.user.get_full_name()
    form = BookingForm(initial=initial)

    if request.method == "POST":
        form = BookingForm(request.POST)
        passengers, errors = _parse_passengers(request.POST)
        for e in errors:
            messages.error(request, e)
        if form.is_valid() and not errors:
            try:
                booking = create_booking(
                    user=request.user,
                    flight_id=flight.pk,
                    cabin=form.cleaned_data["cabin"],
                    passengers=passengers,
                    contact_phone=form.cleaned_data["contact_phone"],
                )
            except BookingError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, "Seats reserved! Complete payment with M-Pesa to confirm your booking.")
                return redirect("payments:pay", reference=booking.reference)

    return render(request, "bookings/book.html", {
        "flight": flight, "form": form, "passengers": passengers, "max_passengers": MAX_PASSENGERS,
    })


@login_required
def my_bookings(request):
    bookings = (
        Booking.objects.filter(user=request.user)
        .select_related("flight__origin", "flight__destination")
        .prefetch_related("passengers")
    )
    return render(request, "bookings/list.html", {"bookings": bookings})


@login_required
def booking_detail(request, reference):
    booking = get_object_or_404(
        Booking.objects.select_related("flight__origin", "flight__destination").prefetch_related("passengers", "payments"),
        reference=reference, user=request.user,
    )
    return render(request, "bookings/detail.html", {"booking": booking})


@login_required
def ticket(request, reference):
    booking = get_object_or_404(
        Booking.objects.select_related("flight__origin", "flight__destination").prefetch_related("passengers"),
        reference=reference, user=request.user, status=Booking.Status.CONFIRMED,
    )
    return render(request, "bookings/ticket.html", {"booking": booking})


@login_required
@require_POST
def cancel(request, reference):
    booking = get_object_or_404(Booking, reference=reference, user=request.user)
    try:
        cancel_booking(booking)
        messages.success(request, f"Booking {booking.reference} cancelled. Any refund is processed by our team within 3 working days.")
    except BookingError as exc:
        messages.error(request, str(exc))
    return redirect("bookings:detail", reference=reference)
