from django.core.management.base import BaseCommand

from bookings.services import expire_unpaid_bookings


class Command(BaseCommand):
    help = "Cancel unpaid bookings older than the payment window and release their seats. Run it from cron every few minutes."

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=None)

    def handle(self, *args, **opts):
        n = expire_unpaid_bookings(opts["minutes"])
        self.stdout.write(self.style.SUCCESS(f"Released {n} unpaid booking(s)."))
