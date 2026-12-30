from django.core.management.base import BaseCommand

from attendance.services import sync_attendance


class Command(BaseCommand):
    help = "Sync punches from the attendance device"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Added {sync_attendance()} punches"))
