from .permissions import is_officer


def roles(request):
    user = request.user
    return {"is_officer": user.is_authenticated and is_officer(user)}
