# Attendance Hub

A Django app that imports biometric attendance punches, handles correction
requests and produces monthly Excel reports.

## Features

- Device adapters: built-in simulator, or an Anviz HTTP bridge (not included)
- Correction requests with manager approval and admin officer control
- Original device times are preserved
- Excel export for any date range
- Monthly reports on a configurable working day, with holidays and email

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py sync_attendance
python manage.py runserver
```

Link users to employees at `/admin/`. Create a group named `Admin Officer`
for officers.

## Real device

```bash
export ATTENDANCE_DEVICE=attendance.devices.anviz_http.AnvizBridgeDevice
export ANVIZ_BRIDGE_URL=http://127.0.0.1:7070
```

## Monthly reports

Run `python manage.py monthly_export` daily (cron or similar).
Email prints to the console until SMTP is configured in `MAILERS`.

## Tests

`python manage.py test`

## Limitations

- Development setup; not hardened for production
- SQLite by default
- Each sync downloads all device records
- Overnight shifts are not handled
