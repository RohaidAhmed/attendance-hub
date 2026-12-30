def is_officer(user):
    return user.is_superuser or user.groups.filter(name="Admin Officer").exists()


def is_manager_of(user, employee):
    manager = employee.manager
    return bool(manager and manager.user_id == user.id)


def allowed_actions(user, req):
    if req.status not in req.OPEN:
        return []
    # Nobody acts on their own request, except a superuser
    if req.employee.user_id == user.id and not user.is_superuser:
        return []
    actions = []
    if req.status == req.Status.PENDING and is_manager_of(user, req.employee):
        actions.append("approve")
    if is_officer(user):
        actions.append("apply")
    if actions:
        actions.append("reject")
    return actions
