from functools import wraps

from django.core.exceptions import PermissionDenied


def admin_required(view):
    """Allow only admin users (staff status) to open the page."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper
