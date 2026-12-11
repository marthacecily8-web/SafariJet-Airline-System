from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .models import Airport, Flight


def home(request):
    upcoming = (
        Flight.objects.select_related("origin", "destination")
        .filter(departure_time__gt=timezone.now(), status__in=["SCHEDULED", "DELAYED"], seats_available__gt=0)
        .order_by("economy_price", "departure_time")[:6]
    )
    return render(request, "home.html", {
        "airports": Airport.objects.all(),
        "deals": upcoming,
        "today": timezone.localdate().isoformat(),
    })


def flight_search(request):
    """The page itself is a React app that talks to /api/flights/."""
    airports = list(Airport.objects.values("code", "city", "name", "country"))
    return render(request, "flights/search.html", {"airports": airports, "today": timezone.localdate().isoformat()})


def flight_detail(request, pk):
    flight = get_object_or_404(Flight.objects.select_related("origin", "destination"), pk=pk)
    return render(request, "flights/detail.html", {"flight": flight})


def page_not_found(request, exception):
    return render(request, "404.html", status=404)
