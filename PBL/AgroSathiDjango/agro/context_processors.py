"""Template context for i18n, client-side translations, and navbar."""

from django.conf import settings
from django.urls import Resolver404, resolve
from django.utils import translation

from .i18n_js import get_js_translations
from .models import Notification


def i18n_context(request):
    lang = translation.get_language() or settings.LANGUAGE_CODE
    lang_key = lang.split("-")[0] if lang else "en"
    languages = getattr(settings, "LANGUAGES", [("en", "English")])

    nav_active = ""
    try:
        match = resolve(request.path_info)
        nav_active = match.url_name or ""
    except Resolver404:
        nav_active = ""

    unread_notifications_count = 0
    profile = None
    if request.user.is_authenticated:
        from .models import FarmerProfile

        profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
        unread_notifications_count = Notification.objects.filter(
            user=request.user, is_read=False
        ).count()

    from .services.location import get_user_location_context

    resolved_location = get_user_location_context(request)

    return {
        "CURRENT_LANGUAGE": lang,
        "CURRENT_LANGUAGE_CODE": lang_key,
        "AVAILABLE_LANGUAGES": languages,
        "js_translations": get_js_translations(),
        "NAV_ACTIVE": nav_active,
        "unread_notifications_count": unread_notifications_count,
        "profile": profile,
        "resolved_location": resolved_location,
    }
