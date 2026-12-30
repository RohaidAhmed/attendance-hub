import json
import os
from datetime import datetime
from urllib.request import urlopen

from django.utils import timezone

from config import settings

from .base import AttendanceDevice, PunchRecord


class AnvizBridgeDevice(AttendanceDevice):
    """Reads punches from a local Anviz-to-HTTP bridge."""

    def __init__(self, url=None, timeout=120):
        self.url = url or settings.ANVIZ_BRIDGE_URL
        self.timeout = timeout

    def fetch_records(self):
        with urlopen(f"{self.url}/records", timeout=self.timeout) as response:
            payload = json.load(response)
        if not payload.get("success"):
            raise RuntimeError(payload.get("error", "Bridge request failed"))

        return [
            PunchRecord(
                employee_code=row["code"],
                # Device time, interpreted in settings.TIME_ZONE
                timestamp=timezone.make_aware(
                    datetime.strptime(row["datetime"], "%Y-%m-%d %H:%M:%S")),
            )
            for row in payload["data"]
        ]
