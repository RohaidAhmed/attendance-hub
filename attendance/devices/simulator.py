import random
from datetime import datetime, time, timedelta

from django.utils import timezone

from .base import AttendanceDevice, PunchRecord


class SimulatedDevice(AttendanceDevice):
    def __init__(self, employees=5, days=30):
        self.employees = employees
        self.days = days

    def fetch_records(self):
        records = []
        today = timezone.localdate()
        for offset in range(1, self.days + 1):
            day = today - timedelta(days=offset)
            if day.weekday() >= 5:  # skip weekends
                continue
            for code in range(1, self.employees + 1):
                rng = random.Random(f"{code}-{day}")  # same data on every run
                for hour in (9, 17):
                    moment = datetime.combine(day, time(hour)) + timedelta(minutes=rng.randint(0, 30))
                    records.append(PunchRecord(code, timezone.make_aware(moment)))
        return records
