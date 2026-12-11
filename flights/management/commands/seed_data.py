import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from flights.models import Airport, Flight

AIRPORTS = [
    ("NBO", "Jomo Kenyatta International", "Nairobi", "Kenya"),
    ("WIL", "Wilson Airport", "Nairobi (Wilson)", "Kenya"),
    ("MBA", "Moi International", "Mombasa", "Kenya"),
    ("KIS", "Kisumu International", "Kisumu", "Kenya"),
    ("EDL", "Eldoret International", "Eldoret", "Kenya"),
    ("MYD", "Malindi Airport", "Malindi", "Kenya"),
    ("LAU", "Manda Airport", "Lamu", "Kenya"),
    ("UKA", "Ukunda Airstrip", "Diani", "Kenya"),
    ("ZNZ", "Abeid Amani Karume International", "Zanzibar", "Tanzania"),
    ("DAR", "Julius Nyerere International", "Dar es Salaam", "Tanzania"),
    ("JRO", "Kilimanjaro International", "Kilimanjaro", "Tanzania"),
    ("EBB", "Entebbe International", "Entebbe", "Uganda"),
    ("KGL", "Kigali International", "Kigali", "Rwanda"),
]

# (origin, destination, minutes, economy price KES)
ROUTES = [
    ("NBO", "MBA", 65, 6500), ("NBO", "KIS", 55, 5800), ("NBO", "EDL", 50, 5400),
    ("NBO", "MYD", 75, 7800), ("NBO", "LAU", 90, 9200), ("NBO", "UKA", 70, 7400),
    ("NBO", "ZNZ", 115, 18500), ("NBO", "DAR", 105, 17200), ("NBO", "JRO", 55, 14800),
    ("NBO", "EBB", 85, 16500), ("NBO", "KGL", 110, 21500), ("WIL", "MBA", 70, 6200),
    ("MBA", "ZNZ", 50, 12500), ("MBA", "LAU", 55, 7200),
]
DEPARTURES = [(6, 30), (11, 15), (16, 45)]


class Command(BaseCommand):
    help = "Create demo airports and 14 days of flights. Use --demo-user to also create demo/demo12345."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14)
        parser.add_argument("--demo-user", action="store_true")

    def handle(self, *args, **opts):
        airports = {}
        for code, name, city, country in AIRPORTS:
            airports[code], _ = Airport.objects.get_or_create(
                code=code, defaults={"name": name, "city": city, "country": country}
            )

        today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        created = 0
        rnd = random.Random(42)
        for day in range(opts["days"]):
            for ri, (o, d, mins, price) in enumerate(ROUTES):
                for di, (h, m) in enumerate(DEPARTURES):
                    if rnd.random() < 0.35:  # not every route runs 3x a day
                        continue
                    dep = today + timedelta(days=day, hours=h, minutes=m)
                    if dep <= timezone.now():
                        continue
                    seats = 76 if mins > 60 else 50
                    number = f"SJ{100 + ri * 10 + di}"
                    _, was_created = Flight.objects.get_or_create(
                        flight_number=number, departure_time=dep,
                        defaults=dict(
                            origin=airports[o], destination=airports[d],
                            arrival_time=dep + timedelta(minutes=mins),
                            aircraft="Dash 8 Q400" if seats == 76 else "ATR 42",
                            economy_price=Decimal(price + rnd.choice([0, 0, 300, 600, -400])),
                            business_price=Decimal(int(price * 2.2)),
                            seats_total=seats, seats_available=seats,
                        ),
                    )
                    created += was_created
        self.stdout.write(self.style.SUCCESS(f"{len(airports)} airports ready, {created} new flights created."))

        if opts["demo_user"]:
            user, made = User.objects.get_or_create(
                username="demo", defaults={"email": "demo@safarijet.co.ke", "first_name": "Demo", "last_name": "Traveller"}
            )
            if made:
                user.set_password("demo12345")
                user.save()
            self.stdout.write(self.style.SUCCESS("Demo user: demo / demo12345"))
