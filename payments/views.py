from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie

from bookings.models import Booking


@login_required
@ensure_csrf_cookie
def pay(request, reference):
    booking = get_object_or_404(
        Booking.objects.select_related("flight__origin", "flight__destination").prefetch_related("passengers"),
        reference=reference, user=request.user,
    )
    if booking.status == Booking.Status.CONFIRMED:
        return redirect("bookings:detail", reference=reference)
    return render(request, "payments/pay.html", {"booking": booking})
