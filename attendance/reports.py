import logging
from calendar import monthrange
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMessage
from django.db.models.functions import Coalesce
from django.utils import timezone

from .exports import build_workbook
from .models import Employee, Holiday, MonthlyReport, MonthOverride, Punch, ReportSettings

logger = logging.getLogger(__name__)


def month_end(month):
    return month.replace(day=monthrange(month.year, month.month)[1])


def run_date(month):
    """Date on which the report for `month` is due."""
    override = MonthOverride.objects.filter(month=month).first()
    if override:
        return override.run_date

    target = ReportSettings.load().working_day
    day = month_end(month)
    holidays = set(Holiday.objects.filter(date__gt=day).values_list("date", flat=True))
    count = 0
    while count < target:
        day += timedelta(days=1)
        if day.weekday() < 5 and day not in holidays:
            count += 1
    return day


def visible_punches(employee_user):
    punches = Punch.objects.filter(employee__user=employee_user).annotate(
        effective=Coalesce("corrected_timestamp", "timestamp"))
    closed = MonthlyReport.objects.filter(
        employee__user=employee_user).values_list("month", flat=True)
    for month in closed:
        punches = punches.exclude(effective__date__range=(month, month_end(month)))
    return punches


def send_report(report):
    employee = report.employee
    cc = [settings.ATTENDANCE_HR_EMAIL]
    if employee.manager and employee.manager.email:
        cc.append(employee.manager.email)
    message = EmailMessage(
        subject=f"Attendance for {report.month:%B %Y}",
        body=f"Hello {employee},\n\nYour attendance report is attached.",
        to=[employee.email], cc=cc,
    )
    message.attach_file(report.file_path)
    message.send()
    report.emailed_at = timezone.now()
    report.save(update_fields=["emailed_at"])


def export_month(month):
    """Create and email reports. Safe to run repeatedly."""
    end = month_end(month)
    folder = Path(ReportSettings.load().export_dir or settings.BASE_DIR / "exports")
    folder.mkdir(parents=True, exist_ok=True)
    failed = []

    for employee in Employee.objects.select_related("manager"):
        try:
            report = MonthlyReport.objects.filter(employee=employee, month=month).first()
            if report and report.emailed_at:
                continue
            has_punches = employee.punches.annotate(
                effective=Coalesce("corrected_timestamp", "timestamp")
            ).filter(effective__date__range=(month, end)).exists()
            if not report and not has_punches:
                continue

            path = folder / f"{employee.code}_{month:%Y-%m}.xlsx"
            if not report or not Path(report.file_path).exists():
                build_workbook(employee, month, end).save(path)
                report, _ = MonthlyReport.objects.update_or_create(
                    employee=employee, month=month, defaults={"file_path": str(path)})
            if employee.email:
                send_report(report)
        except Exception:
            logger.exception("Report failed for employee %s", employee.code)
            failed.append(employee.code)
    return failed
