from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Employee(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="employee",
    )
    code = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    manager = models.ForeignKey(
        "self", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="reports",
    )

    def __str__(self):
        return self.name or f"Employee {self.code}"


class Punch(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="punches")
    timestamp = models.DateTimeField()  # as recorded by the device
    corrected_timestamp = models.DateTimeField(null=True, blank=True)
    added_manually = models.BooleanField(default=False)

    class Meta:
        ordering = ["-timestamp"]
        constraints = [
            models.UniqueConstraint(fields=["employee", "timestamp"], name="unique_punch")
        ]

    @property
    def effective_time(self):
        return self.corrected_timestamp or self.timestamp

    def __str__(self):
        return f"{self.employee} @ {self.timestamp:%Y-%m-%d %H:%M} UTC"


class EditRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Manager approved"
        APPLIED = "applied", "Applied"
        REJECTED = "rejected", "Rejected"

    OPEN = [Status.PENDING, Status.APPROVED]

    employee = models.ForeignKey(
        Employee, null=True, blank=True,
        on_delete=models.CASCADE, related_name="edit_requests")
    punch = models.ForeignKey(  # empty for a missing punch, until applied
        Punch, null=True, blank=True,
        on_delete=models.CASCADE, related_name="edit_requests")
    requested_time = models.DateTimeField()
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+")
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["punch"],
                condition=models.Q(status__in=["pending", "approved"]),
                name="one_open_request_per_punch"),
            models.UniqueConstraint(
                fields=["employee", "requested_time"],
                condition=models.Q(punch__isnull=True, status__in=["pending", "approved"]),
                name="one_open_missing_request"),
        ]

    def save(self, *args, **kwargs):
        if self.punch and not self.employee_id:
            self.employee = self.punch.employee
        super().save(*args, **kwargs)

class Holiday(models.Model):
    date = models.DateField(unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.date} {self.name}"


class ReportSettings(models.Model):
    working_day = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1), MaxValueValidator(15)])
    export_dir = models.CharField(max_length=255, blank=True, help_text="Blank = ./exports")

    class Meta:
        verbose_name_plural = "Report settings"

    def save(self, *args, **kwargs):
        self.pk = 1  # only one row
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        return cls.objects.filter(pk=1).first() or cls()


class MonthOverride(models.Model):
    month = models.DateField(unique=True, help_text="Month being reported (any day in it)")
    run_date = models.DateField()

    def clean(self):
        if self.month:
            self.month = self.month.replace(day=1)


class MonthlyReport(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="monthly_reports")
    month = models.DateField()
    file_path = models.CharField(max_length=500)
    emailed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["employee", "month"], name="one_report_per_month")
        ]

class Leave(models.Model):
    class Kind(models.TextChoices):
        PLANNED = "planned", "Planned"
        CASUAL = "casual", "Casual / other"

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="leaves")
    date = models.DateField()
    kind = models.CharField(max_length=10, choices=Kind.choices)
    half = models.BooleanField("Half day", default=False)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["employee", "date"], name="one_leave_per_day")
        ]
