from django import forms
from django.utils import timezone

from .models import EditRequest, Employee, Leave


class EditRequestForm(forms.ModelForm):
    class Meta:
        model = EditRequest
        fields = ["requested_time", "reason"]
        widgets = {
            "requested_time": forms.DateTimeInput(
                attrs={"type": "datetime-local", "step": "1"},
                format="%Y-%m-%dT%H:%M:%S"
            )
        }

    def clean_requested_time(self):
        value = self.cleaned_data["requested_time"]
        if value > timezone.now():
            raise forms.ValidationError("The time can't be in the future.")

        if self.instance.punch_id is None:
            employee = self.instance.employee
            month = timezone.localtime(value).date().replace(day=1)
            if employee.monthly_reports.filter(month=month).exists():
                raise forms.ValidationError("That month is already closed.")
            if employee.punches.filter(timestamp=value).exists():
                raise forms.ValidationError("A punch already exists at that time.")
            if employee.edit_requests.filter(
                    punch=None, requested_time=value,
                    status__in=EditRequest.OPEN).exists():
                raise forms.ValidationError("You've already requested this punch.")
        return value


class ExportForm(forms.Form):
    employee = forms.ModelChoiceField(queryset=Employee.objects.order_by("code"))
    start = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["start"] > data["end"]:
            raise forms.ValidationError("Start date must not be after end date.")
        return data

class LeaveForm(forms.Form):
    employee = forms.ModelChoiceField(queryset=Employee.objects.order_by("code"))
    kind = forms.ChoiceField(choices=Leave.Kind.choices)
    half = forms.BooleanField(label="Half day", required=False)
    start = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    end = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end and not 0 <= (end - start).days <= 31:
            raise forms.ValidationError("Choose a valid range of up to 32 days.")
        return data
