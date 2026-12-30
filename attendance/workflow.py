from django.core.exceptions import PermissionDenied
from django.db import transaction

from .models import EditRequest, Punch
from .permissions import allowed_actions


@transaction.atomic
def act_on_request(user, pk, action):
    req = EditRequest.objects.select_for_update().get(pk=pk)
    if action not in allowed_actions(user, req):
        raise PermissionDenied

    if action == "approve":
        req.status = req.Status.APPROVED
        req.approved_by = user
    else:
        req.closed_by = user
        if action == "apply":
            if req.punch:
                req.punch.corrected_timestamp = req.requested_time
                req.punch.save(update_fields=["corrected_timestamp"])
            else:
                req.punch, _ = Punch.objects.get_or_create(
                    employee=req.employee, timestamp=req.requested_time,
                    defaults={"added_manually": True})
            req.status = req.Status.APPLIED
        else:
            req.status = req.Status.REJECTED
    req.save()
