from django.contrib import admin

from .models import (EditRequest, Employee, Holiday, MonthlyReport,
                     MonthOverride, Punch, ReportSettings)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "email", "manager", "user")
    search_fields = ("code", "name")


@admin.register(Punch)
class PunchAdmin(admin.ModelAdmin):
    list_display = ("employee", "timestamp", "corrected_timestamp")
    list_filter = ("employee",)
    date_hierarchy = "timestamp"


@admin.register(EditRequest)
class EditRequestAdmin(admin.ModelAdmin):
    list_filter = ("status",)
    list_display = ("employee", "punch", "requested_time", "status", "approved_by", "closed_by")
    readonly_fields = ("employee", "punch", "status", "approved_by", "closed_by")


@admin.register(MonthlyReport)
class MonthlyReportAdmin(admin.ModelAdmin):
    list_display = ("employee", "month", "emailed_at", "file_path")


admin.site.register([Holiday, ReportSettings, MonthOverride])
