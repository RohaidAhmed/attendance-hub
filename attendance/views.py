import logging
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .exports import build_workbook
from .forms import EditRequestForm, ExportForm, LeaveForm
from .models import EditRequest, Holiday, Leave, MonthlyReport, Employee
from .permissions import allowed_actions, is_officer
from .policy import day_records, summarise, year_range
from .reports import visible_punches
from .services import sync_attendance
from .workflow import act_on_request

logger = logging.getLogger(__name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def require_officer(user):
    if not is_officer(user):
        raise PermissionDenied


@login_required
def dashboard(request):
    try:
        month = date.fromisoformat(f"{request.GET['month']}-01")
    except (KeyError, ValueError):
        month = timezone.localdate().replace(day=1)

    context = {"month": month}
    employee = getattr(request.user, "employee", None)
    if employee:
        start, end = year_range(month)
        rows = day_records(employee, start, end)
        closed = MonthlyReport.objects.filter(employee=employee, month=month).exists()
        days = [] if closed else [
            r for r in rows if (r["date"].year, r["date"].month) == (month.year, month.month)]
        context.update(days=days[::-1], closed=closed, summary=summarise(rows),
                       year=f"{start.year}–{end.year}")
    context["my_requests"] = EditRequest.objects.filter(employee__user=request.user)[:20]
    return render(request, "attendance/dashboard.html", context)


@login_required
def leaves(request):
    require_officer(request.user)
    form = LeaveForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        holidays = set(Holiday.objects.values_list("date", flat=True))
        day, count = data["start"], 0
        while day <= data["end"]:
            if day.weekday() < 5 and day not in holidays:
                Leave.objects.update_or_create(
                    employee=data["employee"], date=day,
                    defaults={"kind": data["kind"], "half": data["half"],
                              "marked_by": request.user})
                count += 1
            day += timedelta(days=1)
        messages.success(request, f"Marked {count} day(s).")
        return redirect("leaves")
    recent = Leave.objects.select_related("employee")[:50]
    return render(request, "attendance/leaves.html", {"form": form, "recent": recent})


@login_required
@require_POST
def delete_leave(request, pk):
    require_officer(request.user)
    get_object_or_404(Leave, pk=pk).delete()
    return redirect("leaves")


@login_required
def request_edit(request, punch_id):
    punch = get_object_or_404(visible_punches(request.user), pk=punch_id)
    if punch.edit_requests.filter(status__in=EditRequest.OPEN).exists():
        messages.error(request, "This punch already has an open request.")
        return redirect("dashboard")

    form = EditRequestForm(request.POST or None, instance=EditRequest(punch=punch))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Request submitted.")
        return redirect("dashboard")
    return render(request, "attendance/request_form.html", {"form": form, "punch": punch})


@login_required
def inbox(request):
    queryset = EditRequest.objects.filter(status__in=EditRequest.OPEN).select_related(
        "punch", "employee__manager")
    if not is_officer(request.user):
        queryset = queryset.filter(employee__manager__user=request.user)
    rows = [(req, allowed_actions(request.user, req)) for req in queryset]
    return render(request, "attendance/inbox.html", {"rows": rows})


@login_required
@require_POST
def act(request, pk, action):
    get_object_or_404(EditRequest, pk=pk)
    act_on_request(request.user, pk, action)
    return redirect("inbox")


@login_required
@require_POST
def sync(request):
    require_officer(request.user)
    try:
        added = sync_attendance()
    except Exception:
        logger.exception("Attendance sync failed")
        messages.error(request, "Sync failed. Check the server log.")
    else:
        messages.success(request, f"Added {added} punches.")
    return redirect("export")


@login_required
def export(request):
    require_officer(request.user)
    form = ExportForm(request.GET or None)
    if form.is_valid():
        data = form.cleaned_data
        response = HttpResponse(content_type=XLSX)
        response["Content-Disposition"] = (
            f'attachment; filename="attendance_{data["employee"].code}_'
            f'{data["start"]}_{data["end"]}.xlsx"'
        )
        build_workbook(data["employee"], data["start"], data["end"]).save(response)
        return response
    return render(request, "attendance/export.html", {"form": form})

@login_required
def request_missing(request):
    employee = get_object_or_404(Employee, user=request.user)
    form = EditRequestForm(request.POST or None, instance=EditRequest(employee=employee))
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Request submitted.")
        return redirect("dashboard")
    return render(request, "attendance/request_form.html", {"form": form})
