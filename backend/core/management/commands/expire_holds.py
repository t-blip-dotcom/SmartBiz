from django.core.management.base import BaseCommand

from bookings.services import expire_holds


class Command(BaseCommand):
    help = "Release unpaid online bookings whose slot hold has run out (also done automatically on each request)."

    def handle(self, *a, **o):
        self.stdout.write(f"Released {expire_holds()} expired hold(s).")
