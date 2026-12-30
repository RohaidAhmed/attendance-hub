from datetime import date, time, timedelta

from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Holiday

PLANNED_QUOTA, CASUAL_QUOTA = 10, 20
LATE_FROM = time(9, 45)
REPEAT_WINDOW = timedelta(minutes=2)  # repeated taps count once


def year_range(day):
    start = date(day.year if day.month >= 7 else day.year - 1, 7, 1)
    return start, date(start.year + 1, 6, 30)


def worked_hours(first, last):
    hours = (last - first).total_seconds() / 3600
    weekday = last.weekday()
    if weekday < 5:
        cutoff = time(12, 29) if weekday == 4 else time(13, 29)
        if last.time().replace(second=0) > cutoff:
            hours -= 1
    return max(hours, 0)


def evaluate_day(day, punches, leave, holidays, final):
    working = day.weekday() < 5 and day not in holidays
    first = punches[0] if punches else None
    last = punches[-1] if len(punches) > 1 else None
    row = {
        "date": day, "first": first, "last": last, "others": punches[1:-1],
        "hours": worked_hours(first.local, last.local) if last else None,
        "missing": False, "late": False, "extra": False, "absent": False,
        "casual": 0, "full_leave": False, "half": False, "planned": 0,
    }

    if leave:  # an admin's marking overrides the automatic rules
        amount = 0.5 if leave.half else 1
        if leave.kind == "planned":
            row["planned"] = amount
        else:
            row["casual"] = amount
            row["half" if leave.half else "full_leave"] = True
    elif not final:  # today or later: the day isn't over
        pass
    elif not punches:
        row["absent"] = working
    elif not working:
        row["extra"] = True
    elif not last:
        row["missing"] = True
        row["late"] = LATE_FROM <= first.local.time() < time(12, 0)
    else:
        row["late"] = first.local.time() >= LATE_FROM
        if row["hours"] < 4:
            row["full_leave"], row["casual"] = True, 1
        elif row["hours"] <= 6:
            row["half"], row["casual"] = True, 0.5
    return row


def day_records(employee, start, end):
    today = timezone.localdate()
    punches = (
        employee.punches
        .annotate(effective=Coalesce("corrected_timestamp", "timestamp"))
        .filter(effective__date__range=(start, end))
        .order_by("effective")
    )
    by_day = {}
    for punch in punches:
        punch.local = timezone.localtime(punch.effective).replace(microsecond=0)
        items = by_day.setdefault(punch.local.date(), [])
        if not items or punch.local - items[-1].local >= REPEAT_WINDOW:
            items.append(punch)

    leaves = {x.date: x for x in employee.leaves.filter(date__range=(start, end))}
    holidays = set(Holiday.objects.filter(date__range=(start, end))
                   .values_list("date", flat=True))
    earliest = employee.punches.order_by("timestamp").first()
    first_day = timezone.localtime(earliest.timestamp).date() if earliest else None

    rows = []
    day = start
    while day <= end:
        items, leave = by_day.get(day, []), leaves.get(day)
        tracked = first_day and first_day <= day < today
        if items or leave or tracked:
            rows.append(evaluate_day(day, items, leave, holidays, day < today))
        day += timedelta(days=1)
    return rows


def summarise(rows):
    months = {}
    for row in rows:
        totals = months.setdefault((row["date"].year, row["date"].month), [0, 0])
        totals[0] += row["missing"]
        totals[1] += row["late"]

    deducted = sum((missing // 2 + late // 5) * 0.5 for missing, late in months.values())
    planned = sum(row["planned"] for row in rows)
    casual = sum(row["casual"] for row in rows) + deducted
    return {
        "planned_used": planned, "planned_left": PLANNED_QUOTA - planned,
        "casual_used": casual, "casual_left": CASUAL_QUOTA - casual,
        "deducted": deducted,
    }
