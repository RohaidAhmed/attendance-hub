from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from attendance.reports import export_month, run_date
from attendance.services import sync_attendance


class Command(BaseCommand):
    help = "Export last month's attendance if it is due (run daily)"

    def add_arguments(self, parser):
        parser.add_argument("--date", type=date.fromisoformat, help="Pretend today is this date")

    def handle(self, *args, **options):
        today = options["date"] or timezone.localdate()
        month = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        due = run_date(month)
        if today < due:
            self.stdout.write(f"Not due until {due}")
            return

        sync_attendance()  # if this fails, the month stays open
        failed = export_month(month)
        if failed:
            raise CommandError(f"Failed for employee codes: {failed}")
        self.stdout.write(self.style.SUCCESS(f"Reports done for {month:%B %Y}"))
