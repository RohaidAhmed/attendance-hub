from datetime import datetime

from django.conf import settings
from django.utils import timezone

from .base import AttendanceDevice, PunchRecord


class AnvizDirectDevice(AttendanceDevice):
    def fetch_records(self):
        from .anviz_bridge import AnvizDevice  # loaded only when used

        device = AnvizDevice(
            settings.ANVIZ_DEVICE_ID, settings.ANVIZ_IP, settings.ANVIZ_PORT)
        try:
            device.connect()
            rows = device.download_records()
        finally:
            device.disconnect()

        return [
            PunchRecord(
                row["code"],
                timezone.make_aware(
                    datetime.strptime(row["datetime"], "%Y-%m-%d %H:%M:%S")),
            )
            for row in rows
        ]
