from django.conf import settings
from django.db import transaction
from django.utils.module_loading import import_string

from .models import Employee, Punch


def get_device():
    return import_string(settings.ATTENDANCE_DEVICE)()


@transaction.atomic
def sync_attendance(device=None):
    """Import new punches and return how many were added."""
    device = device or get_device()
    added = 0
    for record in device.fetch_records():
        employee, _ = Employee.objects.get_or_create(code=record.employee_code)
        _, created = Punch.objects.get_or_create(employee=employee, timestamp=record.timestamp)
        added += created
    return added
