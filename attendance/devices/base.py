from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PunchRecord:
    employee_code: int
    timestamp: datetime  # timezone-aware


class AttendanceDevice(ABC):
    @abstractmethod
    def fetch_records(self) -> list[PunchRecord]:
        """Return all punch records held by the device."""
