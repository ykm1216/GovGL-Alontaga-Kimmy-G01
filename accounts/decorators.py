from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import CustomUser


def role_required(role):
    """Require login and a specific role. Other roles are sent back to their
    own dashboard with an error message."""

    def decorator(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.user.role != role:
                messages.error(request, "You do not have access to that page.")
                return redirect("dashboard")
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


patient_required = role_required(CustomUser.Role.PATIENT)
admin_required = role_required(CustomUser.Role.ADMIN)
