from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect


def expert_required(view_func):
    """Decorator for views that checks if the logged-in user is an expert."""

    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if hasattr(request.user, "expert_profile"):
            return view_func(request, *args, **kwargs)
        if request.user.is_staff:
            return view_func(request, *args, **kwargs)
        messages.error(
            request, "Only agriculture experts are authorized to access this page."
        )
        return redirect("dashboard")

    return _wrapped_view


def farmer_required(view_func):
    """Decorator for views that checks if the logged-in user is a farmer (and NOT an expert)."""

    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if hasattr(request.user, "expert_profile"):
            messages.info(request, "Experts are redirected to the Expert Portal.")
            return redirect("expert_dashboard")
        return view_func(request, *args, **kwargs)

    return _wrapped_view
