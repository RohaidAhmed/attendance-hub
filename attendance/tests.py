import tempfile
from datetime import date, datetime, timedelta

import sys
from unittest.mock import patch, MagicMock

from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from attendance.policy import summarise, worked_hours


from .devices.anviz_tcp import AnvizDirectDevice

from .devices.simulator import SimulatedDevice
from .models import EditRequest, Employee, Punch, Holiday, ReportSettings
from .services import sync_attendance
from .workflow import act_on_request
from .reports import export_month, run_date, visible_punches


class SyncTests(TestCase):
    def test_sync_is_idempotent(self):
        device = SimulatedDevice(employees=3, days=14)
        self.assertGreater(sync_attendance(device), 0)
        self.assertEqual(sync_attendance(device), 0)
        self.assertEqual(Employee.objects.count(), 3)


class WorkflowTests(TestCase):
    def setUp(self):
        boss, staff, self.officer = [
            User.objects.create_user(n) for n in ("boss", "staff", "officer")]
        self.officer.groups.add(Group.objects.create(name="Admin Officer"))
        manager = Employee.objects.create(code=1, user=boss)
        employee = Employee.objects.create(code=2, user=staff, manager=manager)
        self.boss = boss
        self.punch = Punch.objects.create(employee=employee, timestamp=timezone.now())
        self.req = EditRequest.objects.create(
            punch=self.punch, reason="Forgot",
            requested_time=timezone.now() - timedelta(hours=1))

    def test_manager_approves_then_officer_applies(self):
        act_on_request(self.boss, self.req.pk, "approve")
        act_on_request(self.officer, self.req.pk, "apply")
        self.punch.refresh_from_db()
        self.assertEqual(self.punch.corrected_timestamp, self.req.requested_time)

    def test_manager_cannot_apply(self):
        with self.assertRaises(PermissionDenied):
            act_on_request(self.boss, self.req.pk, "apply")

    def test_missing_punch_is_created_when_applied(self):
        req = EditRequest.objects.create(
            employee=self.punch.employee, reason="Forgot",
            requested_time=timezone.now() - timedelta(hours=8))
        act_on_request(self.officer, req.pk, "apply")
        req.refresh_from_db()
        self.assertTrue(req.punch.added_manually)

class ExportTests(TestCase):
    def test_only_officer_can_export(self):
        user = User.objects.create_user("u")
        employee = Employee.objects.create(code=9)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/export/").status_code, 403)

        user.groups.add(Group.objects.create(name="Admin Officer"))
        today = timezone.localdate()
        response = self.client.get(
            "/export/", {"employee": employee.pk, "start": today, "end": today})
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])

class ReportTests(TestCase):
    def test_holiday_moves_run_date(self):
        month = date(2026, 11, 1)
        self.assertEqual(run_date(month), date(2026, 12, 3))
        Holiday.objects.create(date=date(2026, 12, 3), name="Test")
        self.assertEqual(run_date(month), date(2026, 12, 4))

    def test_export_emails_once_and_hides_month(self):
        user = User.objects.create_user("e")
        employee = Employee.objects.create(code=5, user=user, email="e@example.com")
        Punch.objects.create(
            employee=employee,
            timestamp=timezone.make_aware(datetime(2026, 11, 10, 9, 0)))

        with tempfile.TemporaryDirectory() as folder:
            ReportSettings.objects.create(export_dir=folder)
            export_month(date(2026, 11, 1))
            export_month(date(2026, 11, 1))

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(visible_punches(user).count(), 0)

class DirectDeviceTests(TestCase):
    def test_parses_records_and_disconnects(self):
        module = MagicMock()
        device = module.AnvizDevice.return_value
        device.download_records.return_value = [
            {"code": 7, "datetime": "2026-11-10 09:05:00"}]

        with patch.dict(sys.modules, {"attendance.devices.anviz_bridge": module}):
            [record] = AnvizDirectDevice().fetch_records()

        self.assertEqual(record.employee_code, 7)
        device.disconnect.assert_called_once()

class PolicyTests(TestCase):
    def test_lunch_hour_is_deducted_after_cutoff(self):
        monday = datetime(2026, 12, 21, 9, 0)
        self.assertAlmostEqual(worked_hours(monday, monday.replace(hour=13, minute=30)), 3.5)
        self.assertAlmostEqual(worked_hours(monday, monday.replace(hour=17, minute=0)), 7)

    def test_deductions_are_monthly(self):
        def row(month, **flags):
            return {"date": date(2026, month, 1), "missing": False, "late": False,
                    "planned": 0, "casual": 0, **flags}

        rows = [row(10, late=True)] * 4 + [row(11, late=True)]
        self.assertEqual(summarise(rows)["casual_used"], 0)
        rows += [row(11, missing=True)] * 2
        self.assertEqual(summarise(rows)["casual_used"], 0.5)

