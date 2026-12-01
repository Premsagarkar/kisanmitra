import base64
import json
import os
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import translation
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .forms import FarmerProfileForm, FarmerRegistrationForm
from .models import (
    ChatHistory,
    CropActivity,
    CropHistory,
    CropWatchlist,
    DiseaseReport,
    FarmerProfile,
    FavoriteScheme,
    ForumComment,
    ForumPost,
    MarketSearchHistory,
    Notification,
    SavedLocation,
    Tutorial,
    WeatherAlert,
    YieldPredictionHistory,
)
from .services.chat import ChatServiceError, check_rate_limit
from .services.chatbot import get_chat_reply
from .services.disease import DiseaseServiceError, predict_disease_from_image
from .services.market import MarketServiceError, fetch_market_prices, records_to_csv
from .services.schemes import ensure_schemes_in_db, get_schemes
from .services.weather import WeatherServiceError, fetch_weather

# Public pages


def home(request):
    """Modern landing page — available to all users (logged-in farmers can still visit)."""
    ensure_schemes_in_db()
    featured_schemes = get_schemes()[:6]
    return render(request, "index.html", {"featured_schemes": featured_schemes})


def about_view(request):
    """About / mission page — public."""
    return render(request, "about.html")


def pricing_view(request):
    """Pricing page — public."""
    return render(request, "pricing.html")


def privacy_view(request):
    """Privacy policy — public."""
    return render(request, "privacy.html")


def terms_view(request):
    """Terms of service — public."""
    return render(request, "terms.html")


def how_it_works_view(request):
    """How it works — public."""
    return render(request, "how_it_works.html")


def contact_view(request):
    """Contact page — public."""
    return render(request, "contact.html")


def public_preview(request):
    """
    Public JSON for landing page widgets (weather + sample/live mandi preview).
    Dynamically resolves coordinates if user is logged in.
    """
    if request.method != "GET":
        return JsonResponse({"error": "GET required"}, status=405)

    preview = {"weather": None, "market": None}

    # Check if client passed query params
    lat_q = request.GET.get("lat")
    lon_q = request.GET.get("lon")
    if lat_q is not None and lon_q is not None:
        try:
            lat = float(lat_q)
            lon = float(lon_q)
            from .services.weather import _reverse_geocode_open_meteo

            city = _reverse_geocode_open_meteo(lat, lon)
            loc_ctx = {
                "latitude": lat,
                "longitude": lon,
                "city": city,
                "state": "",
                "source": "query",
            }
        except Exception:
            from .services.location import get_user_location_context

            loc_ctx = get_user_location_context(request)
    else:
        from .services.location import get_user_location_context

        loc_ctx = get_user_location_context(request)

    try:
        preview["weather"] = fetch_weather(
            city=loc_ctx["city"],
            lat=loc_ctx["latitude"],
            lon=loc_ctx["longitude"],
            language_code="en",
        )
    except WeatherServiceError as exc:
        preview["weather"] = {"error": exc.message}

    try:
        primary_crop = "Tomato"
        if request.user.is_authenticated:
            try:
                primary_crop = request.user.farmer_profile.primary_crop or "Tomato"
            except Exception:
                pass
        preview["market"] = fetch_market_prices(
            crop=primary_crop,
            state=loc_ctx["state"] or "Karnataka",
            limit=5,
            page=1,
            language_code="en",
        )
    except MarketServiceError as exc:
        preview["market"] = {
            "error": exc.message,
            "records": [],
            "setup_url": "https://data.gov.in/",
        }

    return JsonResponse(preview)


SUPPORTED_LANGUAGE_CODES = frozenset(code for code, _ in settings.LANGUAGES)


def _sync_user_language(request, lang_code: str):
    """Persist language to session, cookie, and farmer profile."""
    if lang_code not in SUPPORTED_LANGUAGE_CODES:
        return
    request.session["django_language"] = lang_code
    request.session.modified = True
    translation.activate(lang_code)
    if request.user.is_authenticated:
        profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
        if profile.preferred_language != lang_code:
            profile.preferred_language = lang_code
            profile.save(update_fields=["preferred_language"])


def _safe_redirect_url(request, candidate, fallback):
    """Allow only same-host redirects to prevent open-redirect phishing."""
    from django.utils.http import url_has_allowed_host_and_scheme

    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


@require_POST
def set_language(request):
    """Switch UI language (navbar dropdown)."""
    lang = (request.POST.get("language") or "").strip()
    raw_next = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    next_url = _safe_redirect_url(request, raw_next, "/")

    if lang in SUPPORTED_LANGUAGE_CODES:
        _sync_user_language(request, lang)
        response = redirect(next_url)
        response.set_cookie(
            settings.LANGUAGE_COOKIE_NAME,
            lang,
            max_age=getattr(settings, "LANGUAGE_COOKIE_AGE", 31536000),
        )
        return response

    return redirect(next_url)


# Protected feature pages (login required)


@login_required(login_url="/login/")
def smart_advisory(request):
    return render(request, "smart_advisory.html")


@login_required(login_url="/login/")
def disease_detection_page(request):
    recent_scans = DiseaseReport.objects.filter(user=request.user).order_by(
        "-created_at"
    )[:10]
    return render(request, "disease_detection.html", {"recent_scans": recent_scans})


@login_required(login_url="/login/")
def soil_analysis_page(request):
    return render(request, "soil_analysis.html")


@login_required(login_url="/login/")
def weather_page(request):
    profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
    saved_locations = SavedLocation.objects.filter(user=request.user)

    alert_query = request.GET.get("alert_q", "")
    severity = request.GET.get("severity", "")

    alerts = WeatherAlert.objects.filter(user=request.user)
    if alert_query:
        alerts = alerts.filter(
            Q(alert_type__icontains=alert_query)
            | Q(location_name__icontains=alert_query)
        )
    if severity:
        alerts = alerts.filter(severity=severity)

    locations_with_weather = []
    for loc in saved_locations:
        try:
            wdata = fetch_weather(city=loc.name, lat=loc.latitude, lon=loc.longitude)
            temp = wdata["current"]["temp"]
            cond = wdata["current"]["weather"]
            icon_url = wdata["current"]["icon_url"]
        except Exception:
            temp, cond, icon_url = None, None, None
        locations_with_weather.append(
            {"loc": loc, "temp": temp, "condition": cond, "icon_url": icon_url}
        )

    return render(
        request,
        "weather.html",
        {
            "profile": profile,
            "saved_locations": locations_with_weather,
            "alerts": alerts,
            "alert_q": alert_query,
            "severity_filter": severity,
            "NAV_ACTIVE": "weather",
        },
    )


@login_required(login_url="/login/")
def market_page(request):
    watchlist = CropWatchlist.objects.filter(user=request.user)
    recent_searches = MarketSearchHistory.objects.filter(user=request.user)[:8]

    from .services.location import get_user_location_context

    loc_ctx = get_user_location_context(request)

    default_crop = "Tomato"
    try:
        default_crop = request.user.farmer_profile.primary_crop or "Tomato"
    except Exception:
        pass

    return render(
        request,
        "market_prices.html",
        {
            "watchlist": watchlist,
            "recent_searches": recent_searches,
            "default_state": loc_ctx["state"] or "Karnataka",
            "default_district": loc_ctx["district"] or "",
            "default_crop": default_crop,
        },
    )


@login_required(login_url="/login/")
def chatbot_page(request):
    history = ChatHistory.objects.filter(user=request.user).order_by("-created_at")[:30]
    history = list(reversed(history))
    profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
    return render(
        request,
        "chatbot.html",
        {
            "chat_history": history,
            "profile": profile,
        },
    )


@login_required(login_url="/login/")
def reports_page(request):
    """Farm reports dashboard with real data."""
    yield_history = YieldPredictionHistory.objects.filter(user=request.user)
    disease_reports = DiseaseReport.objects.filter(user=request.user)
    market_searches = MarketSearchHistory.objects.filter(user=request.user)

    reports_list = []

    for y in yield_history:
        reports_list.append(
            {
                "name": f"Yield_Forecast_{y.crop_type}_{y.created_at.strftime('%b%Y')}",
                "date": y.created_at,
                "type": "yield",
                "format": "PDF",
                "size": "1.2 MB",
                "file_name": f"Yield_{y.crop_type}.pdf",
            }
        )

    for d in disease_reports:
        reports_list.append(
            {
                "name": f"Disease_Report_{d.disease.replace(' ', '_')}_{d.created_at.strftime('%b%Y')}",
                "date": d.created_at,
                "type": "disease",
                "format": "PDF",
                "size": "2.1 MB",
                "file_name": f"Disease_{d.id}.pdf",
            }
        )

    for m in market_searches:
        reports_list.append(
            {
                "name": f"Market_Search_{m.crop or 'All'}_{m.created_at.strftime('%b%Y')}",
                "date": m.created_at,
                "type": "mandi",
                "format": "CSV",
                "size": "0.5 MB",
                "file_name": f"Market_{m.id}.csv",
            }
        )

    # Sort by date descending
    reports_list.sort(key=lambda x: x["date"], reverse=True)

    total_pdf = sum(1 for r in reports_list if r["format"] == "PDF")
    total_csv = sum(1 for r in reports_list if r["format"] == "CSV")
    total_mb = round((total_pdf * 1.5) + (total_csv * 0.5), 1)
    storage_pct = min(100, (total_mb / 100.0) * 100)

    context = {
        "reports_list": reports_list,
        "total_pdf": total_pdf,
        "total_csv": total_csv,
        "total_mb": total_mb,
        "storage_pct": storage_pct,
    }

    return render(request, "reports.html", context)


@login_required(login_url="/login/")
def settings_page(request):
    """User preferences and settings."""
    profile, _created = FarmerProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_preferences":
            lang = request.POST.get("preferred_language")
            if lang in SUPPORTED_LANGUAGE_CODES:
                _sync_user_language(request, lang)
            messages.success(request, _("Preferences saved successfully."))
            return redirect("settings_page")
        elif action == "save_profile":
            form = FarmerProfileForm(request.POST, instance=profile)
            if form.is_valid():
                form.save()
                messages.success(request, "Profile updated successfully.")
                return redirect("settings_page")
            else:
                messages.error(request, "Error updating profile. Please check inputs.")

    form = FarmerProfileForm(instance=profile)
    crop_history = CropHistory.objects.filter(user=request.user)[:5]
    disease_reports = DiseaseReport.objects.filter(user=request.user)[:5]

    return render(
        request,
        "settings.html",
        {
            "CURRENT_LANGUAGE_CODE": translation.get_language(),
            "profile": profile,
            "form": form,
            "crop_history": crop_history,
            "disease_reports": disease_reports,
        },
    )


@login_required(login_url="/login/")
def dashboard(request):
    """Farmer dashboard with history summaries and wallet stats."""
    crop_history = CropHistory.objects.filter(user=request.user)[:10]
    disease_reports = DiseaseReport.objects.filter(user=request.user)[:10]

    try:
        yield_history = list(
            YieldPredictionHistory.objects.filter(user=request.user)[:10]
        )
        yield_count = YieldPredictionHistory.objects.filter(user=request.user).count()
    except Exception:
        yield_history = []
        yield_count = 0

    try:
        favorite_schemes_count = FavoriteScheme.objects.filter(
            user=request.user
        ).count()
    except Exception:
        favorite_schemes_count = 0

    profile, _ = FarmerProfile.objects.get_or_create(user=request.user)
    wallet, _ = Wallet.objects.get_or_create(user=request.user)

    context = {
        "profile": profile,
        "wallet": wallet,
        "crop_history": crop_history,
        "disease_reports": disease_reports,
        "yield_history": yield_history,
        "crop_count": CropHistory.objects.filter(user=request.user).count(),
        "disease_count": DiseaseReport.objects.filter(user=request.user).count(),
        "yield_count": yield_count,
        "favorite_schemes_count": favorite_schemes_count,
        "listings_count": MarketListing.objects.filter(seller=request.user).count(),
        "bookings_count": RentalBooking.objects.filter(renter=request.user).count(),
        "consultations_count": Consultation.objects.filter(farmer=request.user).count(),
        "unread_notifications_count": Notification.objects.filter(
            user=request.user, is_read=False
        ).count(),
    }
    return render(request, "dashboard.html", context)


# Authentication


@never_cache
def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = FarmerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Explicit backend required because multiple backends are configured;
            # persist session cookie for 30 days across browser restarts.
            login(request, user, backend="agro.backends.PhoneEmailBackend")
            request.session.set_expiry(60 * 60 * 24 * 30)
            try:
                _sync_user_language(request, user.farmer_profile.preferred_language)
            except FarmerProfile.DoesNotExist:
                pass
            messages.success(
                request, _("Welcome to Kisan Mitra! Your farmer account is ready.")
            )
            return redirect("dashboard")
    else:
        form = FarmerRegistrationForm()

    return render(request, "register.html", {"form": form})


@never_cache
@ensure_csrf_cookie
def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    error = None
    error_safe = False  # whether the error string contains safe HTML
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user:
            # Keep user logged in for 30 days across browser and server restarts
            login(
                request,
                user,
                backend=getattr(user, "backend", "agro.backends.PhoneEmailBackend"),
            )
            request.session.set_expiry(60 * 60 * 24 * 30)
            try:
                _sync_user_language(request, user.farmer_profile.preferred_language)
            except FarmerProfile.DoesNotExist:
                pass
            next_url = _safe_redirect_url(
                request, request.GET.get("next", ""), "/dashboard/"
            )
            return redirect(next_url)

        # Distinguish "account not found" from "wrong password" for clearer UX.
        # Queries the same 3 columns as PhoneEmailBackend (username / email / phone).
        from django.contrib.auth.models import User as _User
        from django.db.models import Q as _Q

        account_exists = _User.objects.filter(
            _Q(username=username)
            | _Q(email__iexact=username)
            | _Q(farmer_profile__phone=username)
        ).exists()

        if account_exists:
            error = "Password is incorrect. Please try again."
        else:
            error = (
                "No account found for that mobile number or email. "
                '<a href="/register/" class="fw-bold" style="color:var(--primary);">Register here</a>.'
            )
            error_safe = True

    return render(request, "login.html", {"error": error, "error_safe": error_safe})


@never_cache
def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out successfully.")
    return redirect("login")


@login_required(login_url="/login/")
def profile_view(request):
    profile, _ = FarmerProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_preferences":
            lang = request.POST.get("preferred_language")
            if lang in SUPPORTED_LANGUAGE_CODES:
                _sync_user_language(request, lang)
            messages.success(request, "Preferences saved successfully.")
            return redirect("profile")
        else:
            form = FarmerProfileForm(request.POST, instance=profile)
            if form.is_valid():
                form.save()
                messages.success(request, "Profile updated successfully.")
                return redirect("profile")
    else:
        form = FarmerProfileForm(instance=profile)

    crop_history = CropHistory.objects.filter(user=request.user)[:5]
    disease_reports = DiseaseReport.objects.filter(user=request.user)[:5]

    return render(
        request,
        "profile.html",
        {
            "form": form,
            "profile": profile,
            "crop_history": crop_history,
            "disease_reports": disease_reports,
            "CURRENT_LANGUAGE_CODE": translation.get_language(),
        },
    )


# API endpoints


@login_required(login_url="/login/")
def schemes_page(request):
    """Government schemes browser page."""
    ensure_schemes_in_db()
    return render(request, "schemes.html")


@login_required(login_url="/login/")
def schemes(request):
    """Return government schemes from database (seeded from official JSON catalog)."""
    ensure_schemes_in_db()
    items = get_schemes(
        category=(
            request.GET.get("category") or request.GET.get("ministry") or ""
        ).strip(),
        state=(request.GET.get("state") or "").strip(),
        search=(request.GET.get("q") or "").strip(),
    )
    return JsonResponse({"schemes": items, "count": len(items)})


@login_required(login_url="/login/")
def weather_api(request):
    """
    POST JSON: { "city": "Pune" } OR { "lat": 18.52, "lon": 73.86 }
    Proxies OpenWeatherMap — API key stays on server only.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST request required"}, status=405)

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON body"}, status=400)

    city = (payload.get("city") or "").strip()
    lat = payload.get("lat")
    lon = payload.get("lon")

    try:
        if lat is not None and lon is not None:
            lat, lon = float(lat), float(lon)
        else:
            lat, lon = None, None

        lang = (
            payload.get("language_code") or getattr(request, "LANGUAGE_CODE", "en")
        ).split("-")[0]
        if not city and lat is None:
            from .services.location import get_user_location_context

            loc_ctx = get_user_location_context(request)
            city = loc_ctx["city"]
            lat = loc_ctx["latitude"]
            lon = loc_ctx["longitude"]
        data = fetch_weather(city=city, lat=lat, lon=lon, language_code=lang)

        # Save generated alerts to database dynamically
        location_name = data.get("city") or city or "Farm"
        for alert in data.get("alerts", []):
            WeatherAlert.objects.get_or_create(
                user=request.user,
                alert_type=alert.get("title", "Alert"),
                severity=alert.get("type", "info"),
                temperature=data["current"].get("temp"),
                rain_alert=(
                    "rain" in alert.get("msg", "").lower()
                    or "precipitation" in alert.get("msg", "").lower()
                ),
                wind_speed=data["current"].get("wind_speed"),
                humidity=data["current"].get("humidity"),
                location_name=location_name,
            )
        return JsonResponse(data)
    except WeatherServiceError as exc:
        body = {"error": exc.message}
        if exc.details:
            body["details"] = exc.details
        return JsonResponse(body, status=exc.status)
    except (TypeError, ValueError):
        return JsonResponse({"error": "Invalid latitude or longitude"}, status=400)
    except Exception as exc:
        return JsonResponse({"error": "Server error", "details": str(exc)}, status=500)


@login_required(login_url="/login/")
def crop_advisory(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST request required"}, status=405)

    try:
        data = json.loads(request.body)
        soil = data.get("soil", "").lower()
        season = data.get("season", "").lower()
        temp = float(data.get("temp", 25))
        ph = float(data.get("ph", 7))
        rainfall = float(data.get("rainfall", 500))

        crop_db = {
            ("loamy", "monsoon"): [("Rice", 0.92), ("Maize", 0.85), ("Soybean", 0.78)],
            ("loamy", "winter"): [("Wheat", 0.94), ("Mustard", 0.80), ("Peas", 0.72)],
            ("loamy", "summer"): [
                ("Sunflower", 0.88),
                ("Groundnut", 0.82),
                ("Mung Bean", 0.70),
            ],
            ("clayey", "monsoon"): [
                ("Rice", 0.95),
                ("Jute", 0.80),
                ("Sugarcane", 0.75),
            ],
            ("clayey", "winter"): [
                ("Wheat", 0.90),
                ("Chickpea", 0.78),
                ("Lentil", 0.72),
            ],
            ("clayey", "summer"): [
                ("Cotton", 0.85),
                ("Groundnut", 0.75),
                ("Sesame", 0.68),
            ],
            ("sandy", "monsoon"): [
                ("Maize", 0.80),
                ("Millet", 0.85),
                ("Groundnut", 0.75),
            ],
            ("sandy", "winter"): [
                ("Barley", 0.88),
                ("Mustard", 0.75),
                ("Chickpea", 0.70),
            ],
            ("sandy", "summer"): [
                ("Watermelon", 0.85),
                ("Muskmelon", 0.80),
                ("Sesame", 0.72),
            ],
            ("black", "monsoon"): [
                ("Cotton", 0.95),
                ("Soybean", 0.85),
                ("Maize", 0.78),
            ],
            ("black", "winter"): [
                ("Wheat", 0.90),
                ("Chickpea", 0.88),
                ("Sorghum", 0.75),
            ],
            ("black", "summer"): [
                ("Sunflower", 0.85),
                ("Groundnut", 0.80),
                ("Mung Bean", 0.72),
            ],
            ("red", "monsoon"): [("Groundnut", 0.88), ("Rice", 0.80), ("Maize", 0.75)],
            ("red", "winter"): [("Wheat", 0.85), ("Lentil", 0.78), ("Mustard", 0.72)],
            ("red", "summer"): [
                ("Groundnut", 0.90),
                ("Sesame", 0.82),
                ("Millet", 0.75),
            ],
        }

        key = (soil, season)
        crops = crop_db.get(key, [("Wheat", 0.75), ("Rice", 0.70), ("Maize", 0.65)])

        if ph < 5.5 or ph > 8.0:
            crops = [(c, max(0.1, p - 0.15)) for c, p in crops]

        predictions = [{"crop": c, "probability": round(p, 2)} for c, p in crops]
        note = (
            f"Based on {soil} soil, {season} season, {temp}°C, "
            f"pH {ph}, {rainfall}mm rainfall."
        )

        # Persist top crop recommendation for logged-in farmer
        if crops:
            top_crop, top_prob = crops[0]
            CropHistory.objects.create(
                user=request.user,
                crop=top_crop,
                soil_type=soil,
                season=season,
                temperature=temp,
                ph=ph,
                rainfall=rainfall,
                probability=top_prob,
                note=note,
            )

        return JsonResponse({"predictions": predictions, "note": note})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@login_required(login_url="/login/")
def detect_disease(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST request required"}, status=405)

    try:
        image = request.FILES.get("image")
        if not image:
            return JsonResponse({"error": "No image uploaded"}, status=400)

        raw = image.read()
        mime = getattr(image, "content_type", None) or "image/jpeg"
        result = predict_disease_from_image(raw, mime=mime)

        predictions = result.get("predictions", [])
        top_solution = result.get("top_solution", [])
        top = (
            predictions[0]
            if predictions
            else {"disease": result.get("disease", "Unknown"), "probability": 0.0}
        )

        report = DiseaseReport.objects.create(
            user=request.user,
            disease=top["disease"],
            confidence=float(top.get("probability", result.get("confidence", 0))),
            image=ContentFile(raw, name=getattr(image, "name", "leaf.jpg")),
            treatment="\n".join(top_solution),
        )

        image_url = None
        if report.image:
            image_url = request.build_absolute_uri(report.image.url)

        Notification.objects.create(
            user=request.user,
            title="Disease Analysis Complete",
            message=f"We analyzed your leaf image. Detected: {report.disease}.",
            category="system",
            link_url="/dashboard/",
        )

        return JsonResponse(
            {
                "predictions": predictions,
                "top_solution": top_solution,
                "report_id": report.id,
                "confidence": float(
                    top.get("probability", result.get("confidence", 0))
                ),
                "image_url": image_url,
                "source": result.get("source", "unknown"),
                "note": result.get("note", ""),
            }
        )
    except DiseaseServiceError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


_SOIL_CROP_OPTIMAL = {
    "wheat": {"N": 50, "P": 30, "K": 80},
    "rice": {"N": 60, "P": 35, "K": 70},
    "cotton": {"N": 55, "P": 25, "K": 90},
    "sugarcane": {"N": 75, "P": 40, "K": 100},
    "maize": {"N": 55, "P": 28, "K": 75},
    "soybean": {"N": 40, "P": 45, "K": 70},
    "onion": {"N": 45, "P": 35, "K": 85},
    "tomato": {"N": 50, "P": 40, "K": 90},
}

_SOIL_TYPE_ADJUST = {
    "clayey": {"N": 1.05, "P": 0.95, "K": 1.0},
    "sandy": {"N": 0.9, "P": 1.1, "K": 1.05},
    "black": {"N": 1.0, "P": 1.0, "K": 1.1},
    "red": {"N": 1.0, "P": 1.05, "K": 0.95},
    "loamy": {"N": 1.0, "P": 1.0, "K": 1.0},
}


def _parse_soil_inputs(body):
    data = json.loads(body)
    return (
        float(data.get("N", 0)),
        float(data.get("P", 0)),
        float(data.get("K", 0)),
        float(data.get("ph", 7)),
        float(data.get("area_ha", 1)),
        data.get("units", "ppm"),
        (data.get("soil_type") or "loamy").strip().lower(),
        (data.get("crop_type") or "wheat").strip().lower(),
    )


def _build_soil_deficits_and_suggestions(nv, pv, kv, optimal, area_ha):
    def deficit(val, opt):
        d = max(0, opt - val)
        return round(d, 1), round(d * area_ha, 1)

    nd, nd_total = deficit(nv, optimal["N"])
    pd_, pd_total = deficit(pv, optimal["P"])
    kd, kd_total = deficit(kv, optimal["K"])

    deficits = {
        "N": {"deficit_kg_per_ha": nd, "total": nd_total},
        "P": {"deficit_kg_per_ha": pd_, "total": pd_total},
        "K": {"deficit_kg_per_ha": kd, "total": kd_total},
    }

    suggestions = []
    if nd > 0:
        suggestions.append(
            {
                "nutrient": "Nitrogen",
                "suggest_apply_kg_per_ha": nd,
                "suggest_apply_total_kg_for_area": nd_total,
                "note": "Apply Urea or DAP",
            }
        )
    if pd_ > 0:
        suggestions.append(
            {
                "nutrient": "Phosphorus",
                "suggest_apply_kg_per_ha": pd_,
                "suggest_apply_total_kg_for_area": pd_total,
                "note": "Apply SSP or DAP",
            }
        )
    if kd > 0:
        suggestions.append(
            {
                "nutrient": "Potassium",
                "suggest_apply_kg_per_ha": kd,
                "suggest_apply_total_kg_for_area": kd_total,
                "note": "Apply MOP",
            }
        )
    if not suggestions:
        suggestions.append(
            {
                "nutrient": "All nutrients",
                "suggest_apply_kg_per_ha": 0,
                "suggest_apply_total_kg_for_area": 0,
                "note": "Soil is well balanced!",
            }
        )
    return deficits, suggestions


def _build_soil_health_and_ph(score, ph, crop_type, soil_type):
    if score >= 3:
        predicted_class = "High Fertility"
        probabilities = {
            "High Fertility": 0.75,
            "Medium Fertility": 0.20,
            "Low Fertility": 0.05,
        }
    elif score >= 2:
        predicted_class = "Medium Fertility"
        probabilities = {
            "High Fertility": 0.20,
            "Medium Fertility": 0.65,
            "Low Fertility": 0.15,
        }
    else:
        predicted_class = "Low Fertility"
        probabilities = {
            "High Fertility": 0.05,
            "Medium Fertility": 0.25,
            "Low Fertility": 0.70,
        }

    if ph < 6.0:
        ph_advice = {
            "status": f"Acidic (pH {ph})",
            "advice": "Apply agricultural lime @ 2-3 tonnes/ha to raise pH.",
        }
    elif ph > 7.5:
        ph_advice = {
            "status": f"Alkaline (pH {ph})",
            "advice": "Apply gypsum or sulfur to lower pH gradually.",
        }
    else:
        ph_advice = {
            "status": f"Optimal (pH {ph})",
            "advice": "pH is in the ideal range for most crops.",
        }

    health_score = int(score / 4 * 100)
    if health_score >= 75:
        health_label = "Good"
        health_summary = (
            f"Soil health is good for {crop_type} on {soil_type} soil. "
            "Maintain organic matter and follow split fertilizer doses."
        )
    elif health_score >= 50:
        health_label = "Moderate"
        health_summary = (
            f"Soil needs improvement for {crop_type} on {soil_type} soil. "
            "Apply recommended fertilizers and monitor pH monthly."
        )
    else:
        health_label = "Poor"
        health_summary = (
            f"Soil is deficient for {crop_type} on {soil_type} soil. "
            "Prioritize NPK correction and soil testing after one season."
        )

    soil_health = {
        "score": health_score,
        "label": health_label,
        "summary": health_summary,
    }
    return predicted_class, probabilities, ph_advice, soil_health


@login_required(login_url="/login/")
def soil_analysis(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST request required"}, status=405)

    try:
        N, P, K, ph, area_ha, units, soil_type, crop_type = _parse_soil_inputs(
            request.body
        )

        base_optimal = _SOIL_CROP_OPTIMAL.get(crop_type, _SOIL_CROP_OPTIMAL["wheat"])
        adj = _SOIL_TYPE_ADJUST.get(soil_type, _SOIL_TYPE_ADJUST["loamy"])
        optimal = {
            "N": round(base_optimal["N"] * adj["N"], 1),
            "P": round(base_optimal["P"] * adj["P"], 1),
            "K": round(base_optimal["K"] * adj["K"], 1),
        }
        factor = 2.0 if units == "kg/ha" else 1.0
        nv, pv, kv = N / factor, P / factor, K / factor

        score = sum(
            [
                nv >= optimal["N"],
                pv >= optimal["P"],
                kv >= optimal["K"],
                6.0 <= ph <= 7.5,
            ]
        )

        deficits, suggestions = _build_soil_deficits_and_suggestions(
            nv, pv, kv, optimal, area_ha
        )
        predicted_class, probabilities, ph_advice, soil_health = (
            _build_soil_health_and_ph(score, ph, crop_type, soil_type)
        )

        return JsonResponse(
            {
                "source": "Rule-based Analysis",
                "predicted_class": predicted_class,
                "probabilities": probabilities,
                "deficits": deficits,
                "suggestions": suggestions,
                "ph_advice": ph_advice,
                "soil_type": soil_type,
                "crop_type": crop_type,
                "optimal_npk": optimal,
                "soil_health": soil_health,
            }
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


# Market / mandi prices


def _market_query_params(request) -> dict:
    """Parse search filters from GET or JSON POST body."""
    if request.method == "POST":
        try:
            payload = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            payload = {}
    else:
        payload = request.GET

    return {
        "crop": (payload.get("crop") or "").strip(),
        "state": (payload.get("state") or "").strip(),
        "district": (payload.get("district") or "").strip(),
        "market": (payload.get("market") or "").strip(),
        "page": int(payload.get("page") or 1),
        "limit": int(payload.get("limit") or 20),
    }


@login_required(login_url="/login/")
def market_prices_api(request):
    """
    GET or POST /api/market-prices/
    Query: crop, state, district, market, page, limit
    """
    if request.method not in ("GET", "POST"):
        return JsonResponse({"error": "GET or POST required"}, status=405)

    params = _market_query_params(request)

    if not params.get("crop") or not params.get("state"):
        from .services.location import get_user_location_context

        loc_ctx = get_user_location_context(request)
        if not params.get("crop"):
            try:
                params["crop"] = request.user.farmer_profile.primary_crop or "Tomato"
            except Exception:
                params["crop"] = "Tomato"
        if not params.get("state"):
            params["state"] = loc_ctx["state"] or "Karnataka"
        if not params.get("district") and loc_ctx.get("district"):
            params["district"] = loc_ctx["district"]

    try:
        lang = getattr(request, "LANGUAGE_CODE", "en")
        data = fetch_market_prices(
            crop=params["crop"],
            state=params["state"],
            district=params["district"],
            market=params["market"],
            page=params["page"],
            limit=params["limit"],
            language_code=lang,
        )

        MarketSearchHistory.objects.create(
            user=request.user,
            crop=params["crop"],
            state=params["state"],
            district=params["district"],
            market=params["market"],
            results_count=len(data.get("records", [])),
        )

        watchlist = list(
            CropWatchlist.objects.filter(user=request.user).values("crop", "state")
        )
        data["watchlist"] = watchlist

        return JsonResponse(data)
    except Exception as exc:
        # Graceful fallback on any error/503 from external Agmarknet API
        from .services.market import (
            INDIAN_STATES,
            _attach_labels,
            _filter_records,
            _load_sample_data,
            build_insights,
        )

        # Load sample data
        sample_records = _load_sample_data()
        filtered = _filter_records(
            sample_records,
            crop=params["crop"],
            state=params["state"],
            district=params["district"],
            market=params["market"],
        )
        if not filtered:
            filtered = sample_records

        page = max(1, params["page"])
        limit = min(max(params["limit"], 1), 100)
        offset = (page - 1) * limit
        paginated_records = filtered[offset : offset + limit]

        # Attach labels and insights
        lang = getattr(request, "LANGUAGE_CODE", "en").split("-")[0]
        with translation.override(lang):
            paginated_records = _attach_labels(paginated_records)
            insights = build_insights(paginated_records)

        try:
            watchlist = list(
                CropWatchlist.objects.filter(user=request.user).values("crop", "state")
            )
        except Exception:
            watchlist = []

        fallback_data = {
            "success": True,
            "fallback": True,
            "source": "sample_fallback",
            "filters": params,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": len(filtered),
                "has_more": (offset + len(paginated_records)) < len(filtered),
            },
            "records": paginated_records,
            "data": paginated_records,
            "insights": insights,
            "watchlist": watchlist,
            "states": INDIAN_STATES,
            "api_configured": False,
        }
        return JsonResponse(fallback_data)


@login_required(login_url="/login/")
def market_export_csv(request):
    """Export current search results as CSV (same filters as market API)."""
    params = _market_query_params(request)
    try:
        lang = getattr(request, "LANGUAGE_CODE", "en")
        data = fetch_market_prices(
            crop=params["crop"],
            state=params["state"],
            district=params["district"],
            market=params["market"],
            page=1,
            limit=100,
            language_code=lang,
        )
        csv_content = records_to_csv(data.get("records", []))
        response = HttpResponse(csv_content, content_type="text/csv; charset=utf-8")
        filename = f"mandi_prices_{params['crop'] or 'all'}.csv".replace(" ", "_")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
    except MarketServiceError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)


@login_required(login_url="/login/")
def market_watchlist_api(request):
    """POST {action: add|remove, crop, state?} — manage favorite crops."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    try:
        payload = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    action = (payload.get("action") or "add").lower()
    crop = (payload.get("crop") or "").strip()
    state = (payload.get("state") or "").strip()

    if not crop:
        return JsonResponse({"error": "crop is required"}, status=400)

    if action == "remove":
        CropWatchlist.objects.filter(
            user=request.user, crop__iexact=crop, state=state
        ).delete()
    else:
        CropWatchlist.objects.get_or_create(
            user=request.user,
            crop=crop,
            state=state,
        )

    items = list(
        CropWatchlist.objects.filter(user=request.user).values("id", "crop", "state")
    )
    return JsonResponse({"watchlist": items})


# Chatbot


def _farmer_context(user) -> dict:
    profile, _ = FarmerProfile.objects.get_or_create(user=user)
    return {
        "name": user.first_name or user.username,
        "village": profile.village,
        "district": profile.district,
        "state": profile.state,
        "primary_crop": profile.primary_crop,
        "farm_size_acres": profile.farm_size_acres,
    }


def _chat_history_for_api(user, limit: int = 10) -> list[dict]:
    rows = ChatHistory.objects.filter(user=user).order_by("-created_at")[:limit]
    turns = []
    for row in reversed(list(rows)):
        turns.append({"role": "user", "content": row.question})
        turns.append({"role": "assistant", "content": row.answer})
    return turns


@login_required(login_url="/login/")
def chat_api(request):
    """
    POST /api/chat/
    JSON: { "message": "..." } or multipart with message + optional image
    Uses session language and farmer profile context.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    try:
        check_rate_limit(request.user.id)
    except ChatServiceError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)

    lang = getattr(request, "LANGUAGE_CODE", "en")
    if hasattr(request.user, "farmer_profile"):
        lang = request.user.farmer_profile.preferred_language or lang
    lang = lang.split("-")[0]

    message = ""
    image_bytes = None
    image_mime = "image/jpeg"
    image_name = "chat_leaf.jpg"

    if request.content_type and "multipart" in request.content_type:
        message = (request.POST.get("message") or "").strip()
        uploaded = request.FILES.get("image")
        if uploaded:
            image_bytes = uploaded.read()
            image_mime = getattr(uploaded, "content_type", None) or image_mime
            image_name = getattr(uploaded, "name", image_name)
    else:
        try:
            payload = json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON"}, status=400)
        message = (payload.get("message") or "").strip()
        lang = (payload.get("language") or lang).split("-")[0]

    try:
        history = _chat_history_for_api(request.user)
        reply, provider = get_chat_reply(
            message=message,
            language_code=lang,
            farmer_context=_farmer_context(request.user),
            history=history,
            image_bytes=image_bytes,
            image_mime=image_mime,
            use_live_context=True,
        )

        chat_image = None
        if image_bytes:
            chat_image = ContentFile(image_bytes, name=image_name)

        record = ChatHistory.objects.create(
            user=request.user,
            question=message or "[Image question]",
            answer=reply,
            language=lang,
            provider=provider,
            image=chat_image,
        )

        # Get TTS audio
        from .services.tts import generate_tts
        from .services.voice_cache import get_cached_voice, set_cached_voice

        audio_bytes = get_cached_voice(reply, lang)
        if not audio_bytes:
            audio_bytes = generate_tts(reply, lang)
            if audio_bytes:
                set_cached_voice(reply, lang, audio_bytes)

        audio_b64 = (
            base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None
        )

        return JsonResponse(
            {
                "reply": reply,
                "provider": provider,
                "language": lang,
                "id": record.id,
                "created_at": record.created_at.isoformat(),
                "audio": audio_b64,
            }
        )
    except ChatServiceError as exc:
        return JsonResponse({"error": exc.message}, status=exc.status)
    except Exception as exc:
        return JsonResponse({"error": "Server error", "details": str(exc)}, status=500)


@login_required(login_url="/login/")
def chatbot_api(request):
    """POST /api/chatbot/ — same as /api/chat/ with enriched farming context."""
    return chat_api(request)


@login_required(login_url="/login/")
def tts_api(request):
    """POST /api/tts/ — request or generate TTS for a specific text and language."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        payload = json.loads(request.body or "{}")
        text = payload.get("text", "").strip()
        lang = payload.get("language", "en").strip()
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    if not text:
        return JsonResponse({"error": "text is required"}, status=400)

    from .services.tts import generate_tts
    from .services.voice_cache import get_cached_voice, set_cached_voice

    audio_bytes = get_cached_voice(text, lang)
    if not audio_bytes:
        audio_bytes = generate_tts(text, lang)
        if audio_bytes:
            set_cached_voice(text, lang, audio_bytes)

    if audio_bytes:
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        return JsonResponse({"audio": audio_b64})
    return JsonResponse({"audio": None, "message": "Fallback to SpeechSynthesis"})


@login_required(login_url="/login/")
def chat_history_api(request):
    """GET /api/chat/history/ — recent messages for current user."""
    if request.method != "GET":
        return JsonResponse({"error": "GET required"}, status=405)

    rows = ChatHistory.objects.filter(user=request.user).order_by("-created_at")[:50]
    data = [
        {
            "id": r.id,
            "question": r.question,
            "answer": r.answer,
            "language": r.language,
            "provider": r.provider,
            "image_url": r.image.url if r.image else None,
            "created_at": r.created_at.isoformat(),
        }
        for r in reversed(list(rows))
    ]
    return JsonResponse({"history": data})


# Calendar


@login_required(login_url="/login/")
def calendar_page(request):
    """Crop calendar and activity reminders."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add":
            CropActivity.objects.create(
                user=request.user,
                crop_name=request.POST.get("crop_name"),
                activity_type=request.POST.get("activity_type"),
                scheduled_date=request.POST.get("scheduled_date"),
                notes=request.POST.get("notes", ""),
            )
            messages.success(request, "Activity added successfully.")
        elif action == "toggle":
            activity_id = request.POST.get("activity_id")
            try:
                act = CropActivity.objects.get(id=activity_id, user=request.user)
                act.completed = not act.completed
                act.save()
            except CropActivity.DoesNotExist:
                pass
        elif action == "delete":
            activity_id = request.POST.get("activity_id")
            CropActivity.objects.filter(id=activity_id, user=request.user).delete()
            messages.success(request, "Activity deleted.")
        return redirect("calendar_page")

    activities = CropActivity.objects.filter(user=request.user).order_by(
        "scheduled_date"
    )
    return render(request, "crop_calendar.html", {"activities": activities})


# Tutorials


@login_required(login_url="/login/")
def tutorials_page(request):
    """Video tutorials and farming tips."""
    category = request.GET.get("category")
    tutorials = Tutorial.objects.all()
    if category:
        tutorials = tutorials.filter(category=category)
    categories = Tutorial.objects.values_list("category", flat=True).distinct()
    return render(
        request,
        "tutorials.html",
        {
            "tutorials": tutorials,
            "categories": categories,
            "selected_category": category,
        },
    )


@login_required(login_url="/login/")
def tutorial_detail(request, pk):
    """Single video tutorial view."""
    tutorial = get_object_or_404(Tutorial, pk=pk)
    return render(request, "tutorial_detail.html", {"tutorial": tutorial})


# Community


@login_required(login_url="/login/")
def community_feed(request):
    """Farmer community forum feed."""
    if request.method == "POST":
        title = request.POST.get("title")
        body = request.POST.get("body")
        if title and body:
            ForumPost.objects.create(
                author=request.user, title=title[:255], body=body[:5000]
            )
            messages.success(request, "Post created successfully.")
            return redirect("community_feed")

    posts = ForumPost.objects.all().order_by("-created_at")
    return render(request, "community_feed.html", {"posts": posts})


@login_required(login_url="/login/")
def post_detail(request, pk):
    """Single forum post and comments."""
    post = get_object_or_404(ForumPost, pk=pk)

    if request.method == "POST":
        body = request.POST.get("body")
        if body:
            ForumComment.objects.create(
                post=post, author=request.user, body=body[:2000]
            )
            messages.success(request, "Comment added.")
            return redirect("post_detail", pk=pk)

    return render(request, "post_detail.html", {"post": post})


# Notifications


@login_required(login_url="/login/")
def notifications_page(request):
    """In-app notification center."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "mark_read":
            notif_id = request.POST.get("notification_id")
            Notification.objects.filter(id=notif_id, user=request.user).update(
                is_read=True
            )
        elif action == "mark_all_read":
            Notification.objects.filter(user=request.user, is_read=False).update(
                is_read=True
            )
        return redirect("notifications_page")

    notifications = Notification.objects.filter(user=request.user).order_by(
        "-created_at"
    )
    return render(request, "notifications.html", {"notifications": notifications})


def trigger_migrations(request):
    import sys

    from django.core.management import call_command
    from django.http import HttpResponse

    try:
        call_command("makemigrations")
        call_command("migrate")

        # Also seed tutorials
        if Tutorial.objects.count() == 0:
            Tutorial.objects.create(
                title="Modern Irrigation",
                description="Learn drip irrigation.",
                video_url="https://www.youtube.com/embed/dQw4w9WgXcQ",
                category="Irrigation",
            )
            Tutorial.objects.create(
                title="Soil Health",
                description="Testing your soil.",
                video_url="https://www.youtube.com/embed/dQw4w9WgXcQ",
                category="Soil",
            )
            Tutorial.objects.create(
                title="Pest Control",
                description="Organic pest control.",
                video_url="https://www.youtube.com/embed/dQw4w9WgXcQ",
                category="Protection",
            )

        return HttpResponse("Migrations and seeding completed successfully.")
    except Exception as e:
        return HttpResponse(f"Error: {str(e)}", status=500)


def fix_videos(request):
    from django.http import HttpResponse

    try:
        tutorials = list(Tutorial.objects.all())
        real_videos = [
            "https://www.youtube.com/watch?v=FJF49lb23b8",  # Drip Irrigation
            "https://www.youtube.com/watch?v=Q0mSjZ-XJ-g",  # Fertigation Basics
            "https://www.youtube.com/watch?v=d_xVv9-XWf0",  # Small Farm Drip
        ]

        for i, tut in enumerate(tutorials):
            tut.video_url = real_videos[i % len(real_videos)]
            tut.save()

        return HttpResponse(
            f"Successfully updated {len(tutorials)} tutorials with real video URLs."
        )
    except Exception as e:
        return HttpResponse(f"Error: {str(e)}", status=500)


from .forms import ConsultationRequestForm
from .models import Consultation, ConsultationImage, ConsultationMessage, ExpertProfile


@login_required(login_url="/login/")
def consultation_request(request):
    if request.method == "POST":
        form = ConsultationRequestForm(request.POST)
        if form.is_valid():
            consultation = form.save(commit=False)
            consultation.farmer = request.user
            consultation._changed_by = request.user
            # Get expert if selected
            expert_id = form.cleaned_data.get("expert_id")
            if expert_id:
                try:
                    from django.contrib.auth.models import User

                    expert = User.objects.get(pk=expert_id)
                    consultation.expert = expert
                except:
                    pass
            consultation.save()

            # Save images
            for f in request.FILES.getlist("images"):
                ConsultationImage.objects.create(consultation=consultation, image=f)

            Notification.objects.create(
                user=request.user,
                title="Consultation Requested",
                message=f'Your request "{consultation.title}" has been submitted successfully.',
                category="system",
            )
            return redirect("consultation_history")
    else:
        form = ConsultationRequestForm()

    experts = ExpertProfile.objects.filter(available=True)
    return render(
        request, "consultation_request.html", {"form": form, "experts": experts}
    )


@login_required(login_url="/login/")
def consultation_history(request):
    base_consultations = Consultation.objects.filter(farmer=request.user)

    total_count = base_consultations.count()
    active_count = base_consultations.filter(
        status__in=["Accepted", "In Progress", "assigned", "under_review", "responded"]
    ).count()
    pending_count = base_consultations.filter(
        status__in=["Pending", "submitted"]
    ).count()
    resolved_count = base_consultations.filter(
        status__in=["Resolved", "solved", "Closed", "closed"]
    ).count()

    consultations = base_consultations.order_by("-updated_at")

    query = request.GET.get("q", "")
    if query:
        consultations = consultations.filter(title__icontains=query)

    status_filter = request.GET.get("status", "")
    if status_filter:
        consultations = consultations.filter(status=status_filter)

    priority_filter = request.GET.get("priority", "")
    if priority_filter:
        consultations = consultations.filter(priority=priority_filter)

    return render(
        request,
        "consultation_history.html",
        {
            "consultations": consultations,
            "query": query,
            "status_filter": status_filter,
            "priority_filter": priority_filter,
            "total_count": total_count,
            "active_count": active_count,
            "pending_count": pending_count,
            "resolved_count": resolved_count,
        },
    )


@login_required(login_url="/login/")
def consultation_detail(request, pk):
    from django.shortcuts import get_object_or_404

    consultation = get_object_or_404(Consultation, pk=pk)

    is_expert = hasattr(request.user, "expert_profile")

    if not is_expert and consultation.farmer != request.user:
        return redirect("dashboard")

    messages_list = consultation.messages.all()

    if request.method == "POST" and is_expert:
        text = request.POST.get("recommendation_text")
        if text:
            consultation.recommendation_text = text
            if "recommendation_file" in request.FILES:
                consultation.recommendation_file = request.FILES["recommendation_file"]
            consultation.status = "Resolved"
            consultation._changed_by = request.user
            consultation.save()

            Notification.objects.create(
                user=consultation.farmer,
                title="Consultation Prescribed",
                message=f'Expert has uploaded a prescription for your consultation "{consultation.title}". Status updated to Resolved.',
                category="system",
            )

    farm_location = None
    try:
        from .models import FarmLocation

        farm_location = FarmLocation.objects.filter(user=consultation.farmer).first()
    except:
        pass

    return render(
        request,
        "consultation_detail.html",
        {
            "consultation": consultation,
            "messages_list": messages_list,
            "is_expert": is_expert,
            "farm_location": farm_location,
        },
    )


@login_required(login_url="/login/")
def expert_dashboard(request):
    if not hasattr(request.user, "expert_profile"):
        return redirect("dashboard")

    consultations = Consultation.objects.filter(expert=request.user).order_by(
        "-created_at"
    )

    status_filter = request.GET.get("status", "")
    if status_filter:
        consultations = consultations.filter(status=status_filter)

    priority_filter = request.GET.get("priority", "")
    if priority_filter:
        consultations = consultations.filter(priority=priority_filter)

    context = {
        "consultations": consultations,
        "status_filter": status_filter,
        "priority_filter": priority_filter,
        "total_count": Consultation.objects.filter(expert=request.user).count(),
        "active_count": Consultation.objects.filter(
            expert=request.user,
            status__in=[
                "assigned",
                "under_review",
                "responded",
                "Accepted",
                "In Progress",
                "Resolved",
            ],
        ).count(),
        "emergency_count": Consultation.objects.filter(
            expert=request.user,
            priority="emergency",
            status__in=["assigned", "under_review", "Accepted", "In Progress"],
        ).count(),
        "solved_count": Consultation.objects.filter(
            expert=request.user, status__in=["solved", "Resolved", "Closed"]
        ).count(),
    }
    return render(request, "expert_dashboard.html", context)


@login_required(login_url="/login/")
def expert_consultation_action(request, pk, action):
    import uuid

    from django.shortcuts import get_object_or_404

    if not hasattr(request.user, "expert_profile"):
        return redirect("dashboard")

    consultation = get_object_or_404(Consultation, pk=pk, expert=request.user)

    if action == "accept":
        consultation.status = "Accepted"
        consultation._changed_by = request.user
        consultation.save()
        Notification.objects.create(
            user=consultation.farmer,
            title="Consultation Accepted",
            message=f"Dr. {request.user.first_name} has accepted your consultation request.",
            category="system",
        )
    elif action == "start":
        consultation.status = "In Progress"
        if (
            not consultation.meeting_link
            and consultation.consultation_type == "video_call"
        ):
            consultation.meeting_link = f"https://meet.jit.si/KisanMitra-Consultation-{consultation.id}-{uuid.uuid4().hex[:6]}"
        consultation._changed_by = request.user
        consultation.save()
        Notification.objects.create(
            user=consultation.farmer,
            title="Consultation In Progress",
            message=f"Consultation room started by Dr. {request.user.first_name}. You can join now.",
            category="system",
        )
    elif action == "reject":
        consultation.expert = None
        consultation.status = "Pending"
        consultation._changed_by = request.user
        consultation.save()

    return redirect("consultation_detail", pk=pk)


@login_required(login_url="/login/")
def resolve_consultation(request, pk):
    from django.shortcuts import get_object_or_404

    consultation = get_object_or_404(Consultation, pk=pk)

    is_expert = hasattr(request.user, "expert_profile")
    if is_expert and consultation.expert != request.user:
        return redirect("expert_dashboard")
    elif not is_expert and consultation.farmer != request.user:
        return redirect("consultation_history")

    consultation.status = "Resolved"
    consultation._changed_by = request.user
    consultation.save()

    if is_expert:
        Notification.objects.create(
            user=consultation.farmer,
            title="Consultation Resolved",
            message=f'Your consultation "{consultation.title}" was marked as resolved.',
            category="system",
        )
        return redirect("consultation_detail", pk=pk)
    else:
        if consultation.expert:
            Notification.objects.create(
                user=consultation.expert,
                title="Consultation Resolved",
                message=f'Farmer marked consultation "{consultation.title}" as resolved.',
                category="system",
            )
        return redirect("consultation_history")


@login_required(login_url="/login/")
def submit_consultation_review(request, pk):
    from .models import Consultation

    consultation = get_object_or_404(Consultation, pk=pk, farmer=request.user)

    if request.method == "POST":
        rating = request.POST.get("rating")
        review_text = request.POST.get("review_text", "").strip()

        if rating:
            consultation.rating = int(rating)
            consultation.review_text = review_text
            consultation.status = "Closed"
            consultation._changed_by = request.user
            consultation.save()

            if consultation.expert:
                Notification.objects.create(
                    user=consultation.expert,
                    title="Consultation Closed",
                    message=f"Farmer marked consultation as closed with a {rating}-star review.",
                    category="system",
                )
            messages.success(
                request, "Feedback submitted successfully! Consultation closed."
            )
    return redirect("consultation_detail", pk=pk)


@login_required(login_url="/login/")
def download_prescription_pdf(request, pk):
    from datetime import datetime

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    consultation = get_object_or_404(Consultation, id=pk)

    is_expert = hasattr(request.user, "expert_profile")
    if (
        consultation.farmer != request.user
        and not is_expert
        and not request.user.is_staff
    ):
        return HttpResponse("Unauthorized", status=403)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="Prescription_{consultation.id}.pdf"'
    )

    doc = SimpleDocTemplate(
        response,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RxTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=colors.HexColor("#0F766E"),
        spaceAfter=15,
    )
    normal_style = styles["Normal"]
    bold_style = ParagraphStyle(
        "RxBold", parent=normal_style, fontName="Helvetica-Bold"
    )

    story.append(
        Paragraph("KisanMitra — Crop Medical Prescription Advisory", title_style)
    )
    story.append(Spacer(1, 10))

    expert_name = "Assigning Expert..."
    if consultation.expert:
        expert_name = (
            f"Dr. {consultation.expert.get_full_name() or consultation.expert.username}"
        )

    details_data = [
        [
            Paragraph("<b>Farmer Name</b>", normal_style),
            Paragraph(
                consultation.farmer.get_full_name() or consultation.farmer.username,
                bold_style,
            ),
        ],
        [
            Paragraph("<b>Crop Type</b>", normal_style),
            Paragraph(consultation.crop_type, bold_style),
        ],
        [
            Paragraph("<b>Assigned Expert</b>", normal_style),
            Paragraph(expert_name, bold_style),
        ],
        [
            Paragraph("<b>Advisory Title</b>", normal_style),
            Paragraph(consultation.title, bold_style),
        ],
        [
            Paragraph("<b>Consultation Date</b>", normal_style),
            Paragraph(consultation.created_at.strftime("%d %B %Y"), bold_style),
        ],
    ]
    t_details = Table(details_data, colWidths=[150, 370])
    t_details.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDFA")),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCFBF1")),
            ]
        )
    )
    story.append(t_details)
    story.append(Spacer(1, 20))

    story.append(
        Paragraph("<b>Expert Diagnosis & Recommendation Notes:</b>", bold_style)
    )
    story.append(Spacer(1, 8))

    notes_text = (
        consultation.recommendation_text or "No diagnosis details submitted yet."
    )
    story.append(Paragraph(notes_text.replace("\n", "<br/>"), normal_style))
    story.append(Spacer(1, 40))

    sig_data = [
        [Paragraph("Expert Signature Stamp", normal_style)],
        [Paragraph(f"<b>{expert_name}</b>", bold_style)],
        [Paragraph("KisanMitra Certified Agriculture Specialist", normal_style)],
    ]
    t_sig = Table(sig_data, colWidths=[300])
    t_sig.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(t_sig)

    doc.build(story)
    return response


@login_required(login_url="/login/")
def send_consultation_message(request, pk):
    from django.shortcuts import get_object_or_404

    consultation = get_object_or_404(Consultation, pk=pk)

    is_expert = hasattr(request.user, "expert_profile")
    if is_expert and consultation.expert != request.user:
        return redirect("expert_dashboard")
    elif not is_expert and consultation.farmer != request.user:
        return redirect("consultation_history")

    if request.method == "POST":
        msg = request.POST.get("message")
        if msg:
            ConsultationMessage.objects.create(
                consultation=consultation,
                sender=request.user,
                message=msg,
                attachment=request.FILES.get("attachment"),
            )
            recipient = consultation.farmer if is_expert else consultation.expert
            if recipient:
                Notification.objects.create(
                    user=recipient,
                    title="New Message",
                    message=f'New message in consultation "{consultation.title}".',
                    category="system",
                )
    return redirect("consultation_detail", pk=pk)


@login_required(login_url="/login/")
def farm_location(request):
    location = None
    if hasattr(request.user, "farm_location"):
        location = request.user.farm_location
    return render(request, "farm_location.html", {"location": location})


def save_farm_location(request):
    import json

    from django.http import JsonResponse

    from .models import FarmLocation
    from .services.weather import _reverse_geocode_open_meteo

    if request.method == "POST":
        try:
            data = json.loads(request.body)
            lat = float(data.get("latitude"))
            lon = float(data.get("longitude"))
            address = data.get("address", "").strip()

            # Reverse geocode if address is empty
            if not address:
                try:
                    address = _reverse_geocode_open_meteo(lat, lon)
                except Exception:
                    address = f"{lat:.4f}, {lon:.4f}"

            # Extract city & state for session caching/convenience
            city = "Farm"
            state = ""
            if address and "," in address:
                parts = address.split(",")
                city = parts[0].strip()
                state = parts[1].strip() if len(parts) > 1 else ""
            else:
                city = address or "Farm"

            # Save to user's FarmLocation only if logged in
            if request.user.is_authenticated:
                farm_loc, created = FarmLocation.objects.update_or_create(
                    user=request.user,
                    defaults={"latitude": lat, "longitude": lon, "address": address},
                )

            request.session["user_lat"] = lat
            request.session["user_lon"] = lon
            request.session["user_city"] = city
            request.session["user_state"] = state
            request.session.modified = True

            return JsonResponse({"success": True, "city": city, "state": state})
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"error": "Invalid request method"}, status=400)


def temp_run_migrations(request):
    import subprocess
    import sys

    from django.http import JsonResponse

    try:
        res1 = subprocess.run(
            [sys.executable, "manage.py", "makemigrations"],
            capture_output=True,
            text=True,
        )
        res2 = subprocess.run(
            [sys.executable, "manage.py", "migrate"], capture_output=True, text=True
        )
        return JsonResponse(
            {
                "success": True,
                "makemigrations_out": res1.stdout,
                "makemigrations_err": res1.stderr,
                "migrate_out": res2.stdout,
                "migrate_err": res2.stderr,
            }
        )
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})


# 2. ENTERPRISE AND MARKETPLACE VIEWS
import uuid

from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .forms import (
    EquipmentForm,
    InsuranceApplicationForm,
    LoanApplicationForm,
    LoanDocumentForm,
    MarketListingForm,
    MarketReviewForm,
    RentalBookingForm,
    RentalReviewForm,
    WalletDepositForm,
)
from .models import (
    CartItem,
    Equipment,
    EquipmentImage,
    InsuranceApplication,
    InsurancePlan,
    LoanApplication,
    LoanDocument,
    LoanPlan,
    MarketImage,
    MarketListing,
    MarketOrder,
    MarketOrderItem,
    MarketPurchase,
    MarketReview,
    Notification,
    RentalBooking,
    RentalReview,
    RewardPointDetail,
    Wallet,
    WalletTransaction,
    Wishlist,
)


def marketplace_list(request):
    from django.db.models import Avg

    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    organic = request.GET.get("organic", "").strip()
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()
    location = request.GET.get("location", "").strip()
    verified_only = request.GET.get("verified") == "yes"
    sort_by = request.GET.get("sort_by", "").strip()

    # 1. Stats Section (real backend aggregated data)
    total_listings_count = MarketListing.objects.filter(
        status="Available", stock__gt=0
    ).count()
    active_farmers_count = (
        MarketListing.objects.filter(status="Available", stock__gt=0)
        .values("seller")
        .distinct()
        .count()
    )
    orders_completed_count = MarketOrder.objects.filter(
        status__in=["Delivered", "Completed"]
    ).count()
    avg_rating_val = MarketReview.objects.aggregate(Avg("rating"))["rating__avg"]
    if avg_rating_val is not None:
        average_rating = round(float(avg_rating_val), 1)
    else:
        average_rating = "No ratings yet"

    # 2. Featured Products
    featured_listings = (
        MarketListing.objects.filter(is_featured=True, status="Available", stock__gt=0)
        .select_related("seller__farmer_profile")
        .prefetch_related("images", "reviews")
        .annotate(average_rating=Avg("reviews__rating"))[:6]
    )

    # 3. Dropdowns for filters populated from real DB data
    db_locations = list(
        MarketListing.objects.filter(status="Available", stock__gt=0)
        .values_list("location", flat=True)
        .distinct()
        .order_by("location")
    )
    db_categories = list(
        MarketListing.objects.filter(status="Available", stock__gt=0)
        .values_list("category", flat=True)
        .distinct()
        .order_by("category")
    )

    # Base listings queryset with select_related / prefetch_related to avoid N+1 queries
    listings = (
        MarketListing.objects.filter(status="Available", stock__gt=0)
        .select_related("seller__farmer_profile")
        .prefetch_related("images", "reviews")
        .annotate(average_rating=Avg("reviews__rating"))
    )

    # Apply filters
    if query:
        listings = listings.filter(
            Q(crop_name__icontains=query) | Q(description__icontains=query)
        )
    if category:
        listings = listings.filter(category=category)
    if organic == "yes":
        listings = listings.filter(is_organic=True)
    if location:
        listings = listings.filter(location=location)
    if verified_only:
        listings = listings.filter(seller__farmer_profile__is_verified=True)

    if min_price:
        try:
            listings = listings.filter(price__gte=float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            listings = listings.filter(price__lte=float(max_price))
        except ValueError:
            pass

    # Apply Sorting
    if sort_by == "newest":
        listings = listings.order_by("-created_at")
    elif sort_by == "price_asc":
        listings = listings.order_by("price")
    elif sort_by == "price_desc":
        listings = listings.order_by("-price")
    elif sort_by == "best_rated":
        listings = listings.order_by("-average_rating", "-created_at")
    else:
        listings = listings.order_by("-created_at")

    paginator = Paginator(listings, 9)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    cart_count = 0
    if request.user.is_authenticated:
        cart_count = CartItem.objects.filter(user=request.user).count()

    # Trending Categories counts
    TRENDING_CATEGORIES = [
        "Seeds",
        "Fertilizers",
        "Pesticides",
        "Grains",
        "Vegetables",
        "Fruits",
    ]
    trending_categories = []
    for cat in TRENDING_CATEGORIES:
        count = MarketListing.objects.filter(
            category=cat, status="Available", stock__gt=0
        ).count()
        trending_categories.append({"name": cat, "count": count})

    return render(
        request,
        "marketplace_list.html",
        {
            "page_obj": page_obj,
            "query": query,
            "category": category,
            "organic": organic,
            "min_price": min_price,
            "max_price": max_price,
            "location": location,
            "verified_only": verified_only,
            "sort_by": sort_by,
            "cart_count": cart_count,
            "total_listings_count": total_listings_count,
            "active_farmers_count": active_farmers_count,
            "orders_completed_count": orders_completed_count,
            "average_rating": average_rating,
            "featured_listings": featured_listings,
            "db_locations": db_locations,
            "db_categories": db_categories,
            "trending_categories": trending_categories,
            "NAV_ACTIVE": "marketplace",
        },
    )


@login_required(login_url="/login/")
def marketplace_create(request):
    if request.method == "POST":
        form = MarketListingForm(request.POST)
        if form.is_valid():
            # Validate that at least one image is uploaded
            if not request.FILES.getlist("images"):
                form.add_error(None, "At least one product image is required.")
            else:
                listing = form.save(commit=False)
                listing.seller = request.user
                listing.save()

                for file in request.FILES.getlist("images"):
                    MarketImage.objects.create(listing=listing, image=file)

                messages.success(request, "Listing created successfully.")
                return redirect("marketplace_list")
    else:
        form = MarketListingForm()
    return render(request, "marketplace_create.html", {"form": form})


def get_ai_recommendations(user, current_listing_id=None):
    recommendations = MarketListing.objects.filter(status="Available")
    if current_listing_id:
        recommendations = recommendations.exclude(id=current_listing_id)

    if user.is_authenticated:
        wishlist_categories = set(
            Wishlist.objects.filter(user=user).values_list(
                "listing__category", flat=True
            )
        )
        purchased_categories = set(
            MarketPurchase.objects.filter(buyer=user).values_list(
                "listing__category", flat=True
            )
        )
        preferred_categories = wishlist_categories.union(purchased_categories)
        if preferred_categories:
            recs = recommendations.filter(category__in=preferred_categories)
            if recs.exists():
                return (
                    recs.select_related("seller__farmer_profile")
                    .prefetch_related("images")
                    .order_by("-created_at")[:4]
                )

    # Fallback to top-rated/recently listed items
    from django.db.models import Avg

    return (
        recommendations.select_related("seller__farmer_profile")
        .prefetch_related("images")
        .annotate(avg_rating=Avg("reviews__rating"))
        .order_by("-avg_rating", "-created_at")[:4]
    )


def marketplace_detail(request, pk):
    listing = get_object_or_404(
        MarketListing.objects.select_related("seller__farmer_profile").prefetch_related(
            "images", "reviews__buyer"
        ),
        pk=pk,
    )
    reviews = listing.reviews.all()
    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = Wishlist.objects.filter(
            user=request.user, listing=listing
        ).exists()

    if request.method == "POST":
        if not request.user.is_authenticated:
            messages.error(request, "You must be logged in to leave a review.")
            return redirect("login")
        review_form = MarketReviewForm(request.POST)
        if review_form.is_valid():
            review = review_form.save(commit=False)
            review.buyer = request.user
            review.listing = listing
            review.save()
            messages.success(request, "Review submitted.")
            return redirect("marketplace_detail", pk=pk)
    else:
        review_form = MarketReviewForm()

    related_products = (
        MarketListing.objects.filter(category=listing.category, status="Available")
        .exclude(pk=listing.pk)
        .prefetch_related("images")[:4]
    )
    ai_recs = get_ai_recommendations(request.user, current_listing_id=listing.pk)

    return render(
        request,
        "marketplace_detail.html",
        {
            "listing": listing,
            "reviews": reviews,
            "in_wishlist": in_wishlist,
            "review_form": review_form,
            "related_products": related_products,
            "ai_recommendations": ai_recs,
        },
    )


@login_required(login_url="/login/")
def marketplace_edit(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, seller=request.user)
    if request.method == "POST":
        form = MarketListingForm(request.POST, instance=listing)
        if form.is_valid():
            form.save()
            for file in request.FILES.getlist("images"):
                MarketImage.objects.create(listing=listing, image=file)
            messages.success(request, "Listing updated successfully.")
            return redirect("marketplace_detail", pk=listing.pk)
    else:
        form = MarketListingForm(instance=listing)
    return render(
        request,
        "marketplace_create.html",
        {"form": form, "edit": True, "listing": listing},
    )


@login_required(login_url="/login/")
def marketplace_delete(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, seller=request.user)
    listing.delete()
    messages.success(request, "Listing deleted successfully.")
    return redirect("marketplace_list")


@login_required(login_url="/login/")
def marketplace_deactivate(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, seller=request.user)
    listing.status = "Expired"
    listing.save()
    messages.success(request, f"Listing '{listing.crop_name}' deactivated.")
    return redirect("marketplace_my_listings")


@login_required(login_url="/login/")
def marketplace_activate(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, seller=request.user)
    listing.status = "Available"
    listing.save()
    messages.success(request, f"Listing '{listing.crop_name}' activated.")
    return redirect("marketplace_my_listings")


@login_required(login_url="/login/")
def marketplace_out_of_stock(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, seller=request.user)
    listing.stock = 0
    listing.status = "Sold"
    listing.save()
    messages.success(request, f"Listing '{listing.crop_name}' marked out of stock.")
    return redirect("marketplace_my_listings")


@login_required(login_url="/login/")
def marketplace_buy(request, pk):
    from django.urls import reverse

    listing = get_object_or_404(MarketListing, pk=pk)
    if listing.status != "Available" or listing.stock <= 0:
        messages.error(request, "Listing is no longer available.")
        return redirect("marketplace_detail", pk=pk)

    if listing.seller == request.user:
        messages.error(request, "You cannot buy your own listing.")
        return redirect("marketplace_detail", pk=pk)

    qty = int(request.POST.get("quantity") or request.GET.get("quantity") or 1)
    return redirect(
        f"{reverse('marketplace_checkout')}?buy_now=1&listing_id={listing.pk}&quantity={qty}"
    )


@login_required(login_url="/login/")
def toggle_wishlist(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk)
    wish, created = Wishlist.objects.get_or_create(user=request.user, listing=listing)
    if not created:
        wish.delete()
        messages.success(request, "Removed from wishlist.")
    else:
        messages.success(request, "Added to wishlist.")
    return redirect("marketplace_detail", pk=pk)


# 3. FARM EQUIPMENT RENTAL VIEWS


@login_required(login_url="/login/")
def equipment_list(request):
    query = request.GET.get("q", "")
    category = request.GET.get("category", "")
    equipments = Equipment.objects.filter(is_active=True)

    if query:
        equipments = equipments.filter(name__icontains=query)
    if category:
        equipments = equipments.filter(category=category)

    return render(
        request,
        "equipment_list.html",
        {
            "equipments": equipments,
            "query": query,
            "category": category,
            "NAV_ACTIVE": "equipment",
        },
    )


@login_required(login_url="/login/")
def equipment_create(request):
    if request.method == "POST":
        form = EquipmentForm(request.POST)
        if form.is_valid():
            equipment = form.save(commit=False)
            equipment.owner = request.user
            equipment.save()
            for file in request.FILES.getlist("images"):
                EquipmentImage.objects.create(equipment=equipment, image=file)
            messages.success(request, "Equipment listed successfully.")
            return redirect("equipment_list")
    else:
        form = EquipmentForm()
    return render(request, "equipment_create.html", {"form": form})


@login_required(login_url="/login/")
def equipment_detail(request, pk):
    equipment = get_object_or_404(Equipment, pk=pk)
    bookings = equipment.bookings.filter(status__in=["Pending", "Approved"])
    reviews = equipment.reviews.all()

    if request.method == "POST":
        form = RentalBookingForm(request.POST)
        if form.is_valid():
            start_date = form.cleaned_data["start_date"]
            end_date = form.cleaned_data["end_date"]

            if start_date < timezone.now().date():
                messages.error(request, "Start date cannot be in the past.")
                return redirect("equipment_detail", pk=pk)
            if start_date > end_date:
                messages.error(request, "End date must be after start date.")
                return redirect("equipment_detail", pk=pk)

            overlap = RentalBooking.objects.filter(
                equipment=equipment,
                status__in=["Pending", "Approved"],
                start_date__lte=end_date,
                end_date__gte=start_date,
            ).exists()

            if overlap:
                messages.error(
                    request, "This equipment is already booked for the selected dates."
                )
                return redirect("equipment_detail", pk=pk)

            days = (end_date - start_date).days + 1
            daily = equipment.daily_rate if equipment.daily_rate else 100
            total_price = daily * days

            renter_wallet, _ = Wallet.objects.get_or_create(user=request.user)
            if renter_wallet.virtual_balance < total_price + equipment.security_deposit:
                messages.error(
                    request,
                    f"Insufficient wallet balance. Total cost (including ₹{equipment.security_deposit} security deposit) is ₹{total_price + equipment.security_deposit}.",
                )
                return redirect("wallet_dashboard")

            with transaction.atomic():
                renter_wallet.virtual_balance -= (
                    total_price + equipment.security_deposit
                )
                renter_wallet.save()

                RentalBooking.objects.create(
                    renter=request.user,
                    equipment=equipment,
                    start_date=start_date,
                    end_date=end_date,
                    total_price=total_price,
                )

                WalletTransaction.objects.create(
                    wallet=renter_wallet,
                    amount=-(total_price + equipment.security_deposit),
                    transaction_type="Debit",
                    description=f"Booked rental: {equipment.name} (Deposit included)",
                )

                Notification.objects.create(
                    user=equipment.owner,
                    title="Rental Booking Request",
                    message=f"{request.user.username} requested to book {equipment.name} from {start_date} to {end_date}.",
                    category="system",
                )

            messages.success(
                request,
                f"Booking request submitted successfully. ₹{total_price + equipment.security_deposit} deducted from wallet.",
            )
            return redirect("unified_orders")
    else:
        form = RentalBookingForm()

    return render(
        request,
        "equipment_detail.html",
        {
            "equipment": equipment,
            "bookings": bookings,
            "reviews": reviews,
            "form": form,
        },
    )


@login_required(login_url="/login/")
def approve_booking(request, pk):
    booking = get_object_or_404(RentalBooking, pk=pk, equipment__owner=request.user)
    if booking.status == "Pending":
        with transaction.atomic():
            booking.status = "Approved"
            booking.save()

            owner_wallet, _ = Wallet.objects.get_or_create(user=request.user)
            owner_wallet.virtual_balance += booking.total_price
            owner_wallet.save()

            WalletTransaction.objects.create(
                wallet=owner_wallet,
                amount=booking.total_price,
                transaction_type="Credit",
                description=f"Rental approved: {booking.equipment.name}",
            )

            Notification.objects.create(
                user=booking.renter,
                title="Rental Approved!",
                message=f"Your booking for {booking.equipment.name} has been approved by the owner.",
                category="system",
            )
        messages.success(request, "Booking approved successfully.")
    return redirect("unified_orders")


@login_required(login_url="/login/")
def reject_booking(request, pk):
    booking = get_object_or_404(RentalBooking, pk=pk, equipment__owner=request.user)
    if booking.status == "Pending":
        with transaction.atomic():
            booking.status = "Rejected"
            booking.save()

            # Refund renter
            renter_wallet, _ = Wallet.objects.get_or_create(user=booking.renter)
            refund_amount = booking.total_price + booking.equipment.security_deposit
            renter_wallet.virtual_balance += refund_amount
            renter_wallet.save()

            WalletTransaction.objects.create(
                wallet=renter_wallet,
                amount=refund_amount,
                transaction_type="Refund",
                description=f"Refund for rejected rental: {booking.equipment.name}",
            )

            Notification.objects.create(
                user=booking.renter,
                title="Rental Booking Rejected",
                message=f"Your booking for {booking.equipment.name} was rejected. Funds refunded to wallet.",
                category="system",
            )
        messages.success(request, "Booking rejected. Funds refunded to renter.")
    return redirect("unified_orders")


# 4. LOAN & 5. INSURANCE CENTER VIEWS


def _seed_default_loan_plans(LoanPlan):
    """Create starter loan plans when the database has no active plans."""
    if LoanPlan.objects.filter(is_active=True).count() != 0:
        return
    LoanPlan.objects.create(
        bank="State Bank of India",
        category="Kisan Credit Card (KCC)",
        interest_rate=7.00,
        eligibility="Min Credit Score: 600, Land Size > 0.5 Acres, Crops: Rice, Wheat, Cotton, Tomato, Sugarcane",
        documents_required="Aadhaar Card, PAN Card, Land Records, Income Certificate, Bank Passbook",
        processing_time="5-7 Working Days",
        max_amount=300000.00,
        is_active=True,
    )
    LoanPlan.objects.create(
        bank="HDFC Bank",
        category="Agri Gold Loan",
        interest_rate=9.50,
        eligibility="Min Credit Score: 650, Open to all farmers. Gold ornaments required as collateral",
        documents_required="Aadhaar Card, Gold Valuation Report, Land cultivation proof",
        processing_time="24 Hours",
        max_amount=1000000.00,
        is_active=True,
    )
    LoanPlan.objects.create(
        bank="NABARD Rural Development",
        category="Farm Mechanisation Loan",
        interest_rate=8.50,
        eligibility="Min Credit Score: 680, Land Size > 2.0 Acres, Min Annual Income: ₹1,20,000",
        documents_required="Aadhaar Card, PAN Card, Tractor/Equipment quotation, Income Certificate",
        processing_time="10-14 Working Days",
        max_amount=500000.00,
        is_active=True,
    )


def _build_loan_eligibility_list(
    plans, credit_score, farm_size, primary_crop, annual_income
):
    plans_with_eligibility = []
    valid_kcc_crops = [
        "rice",
        "wheat",
        "cotton",
        "tomato",
        "sugarcane",
        "maize",
        "soybean",
    ]

    for plan in plans:
        is_eligible = True
        reasons = []
        is_recommended = False
        plan_name = plan.bank.lower() + " " + plan.category.lower()

        if "kisan credit card" in plan_name or "kcc" in plan_name:
            if credit_score < 600:
                is_eligible = False
                reasons.append(
                    f"Credit score must be at least 600 (Current: {credit_score})"
                )
            if farm_size < 0.5:
                is_eligible = False
                reasons.append(
                    f"Minimum land size required is 0.5 acres (Current: {farm_size} acres)"
                )
            if primary_crop and primary_crop not in valid_kcc_crops:
                is_eligible = False
                reasons.append(
                    f"Crop '{primary_crop.capitalize()}' is not supported under KCC (Requires: Rice, Wheat, etc.)"
                )
            if is_eligible:
                is_recommended = True
        elif "gold loan" in plan_name:
            if credit_score < 650:
                is_eligible = False
                reasons.append(
                    f"Credit score must be at least 650 (Current: {credit_score})"
                )
        elif (
            "mechanisation" in plan_name
            or "tractor" in plan_name
            or "equipment" in plan_name
        ):
            if credit_score < 680:
                is_eligible = False
                reasons.append(
                    f"Credit score must be at least 680 (Current: {credit_score})"
                )
            if farm_size < 2.0:
                is_eligible = False
                reasons.append(
                    f"Minimum land size required for farm machinery financing is 2.0 acres (Current: {farm_size} acres)"
                )
            if annual_income < 120000:
                is_eligible = False
                reasons.append(
                    f"Minimum annual farm income required is ₹1,20,000 (Current: ₹{annual_income:,.2f})"
                )
        elif credit_score < 620:
            is_eligible = False
            reasons.append(
                f"Credit score must be at least 620 (Current: {credit_score})"
            )

        plans_with_eligibility.append(
            {
                "id": plan.id,
                "bank": plan.bank,
                "category": plan.category,
                "interest_rate": plan.interest_rate,
                "eligibility": plan.eligibility,
                "documents_required": plan.documents_required,
                "processing_time": plan.processing_time,
                "max_amount": plan.max_amount,
                "is_eligible": is_eligible,
                "reasons": reasons,
                "is_recommended": is_recommended,
            }
        )
    return plans_with_eligibility


def _handle_loan_application_post(
    request, credit_score, LoanPlan, LoanApplication, LoanDocument
):
    plan_id = request.POST.get("plan_id")
    plan = get_object_or_404(LoanPlan, id=plan_id)

    aadhaar_no = request.POST.get("aadhaar_no", "").strip()
    pan_no = request.POST.get("pan_no", "").strip()
    app_income = request.POST.get("income", "").strip()
    app_farm_size = request.POST.get("farm_size", "").strip()
    app_crop = request.POST.get("crop_type", "").strip()

    if not aadhaar_no or len(aadhaar_no) != 12 or not aadhaar_no.isdigit():
        messages.error(request, "Invalid Aadhaar Number. It must be exactly 12 digits.")
        return redirect("loan_center")
    if not pan_no or len(pan_no) != 10:
        messages.error(
            request,
            "Invalid PAN Number. It must be exactly 10 alphanumeric characters.",
        )
        return redirect("loan_center")

    tracking_id = str(uuid.uuid4())[:8].upper()
    app = LoanApplication.objects.create(
        farmer=request.user,
        plan=plan,
        tracking_id=tracking_id,
        status="Submitted",
        income=float(app_income) if app_income else None,
        credit_score=credit_score,
        farm_size_acres=float(app_farm_size) if app_farm_size else None,
        crop_type=app_crop,
        aadhaar_no=aadhaar_no,
        pan_no=pan_no,
    )

    doc_files = {
        "Aadhaar Card": request.FILES.get("aadhaar_file"),
        "PAN Card": request.FILES.get("pan_file"),
        "Land Records": request.FILES.get("land_records_file"),
        "Income Certificate": request.FILES.get("income_cert_file"),
        "Bank Passbook": request.FILES.get("bank_passbook_file"),
    }
    for doc_type, file in doc_files.items():
        if file:
            LoanDocument.objects.create(
                application=app, file=file, document_type=doc_type
            )

    Notification.objects.create(
        user=request.user,
        title="Loan Application Submitted",
        message=f"Applied for {plan.bank} {plan.category} loan. Tracking ID: {tracking_id}.",
        category="scheme",
    )
    messages.success(
        request, f"Loan application submitted successfully! Tracking ID: {tracking_id}"
    )
    return redirect("unified_orders")


@login_required(login_url="/login/")
def loan_center(request):
    from .models import LoanApplication, LoanDocument, LoanPlan

    _seed_default_loan_plans(LoanPlan)

    try:
        profile = request.user.farmer_profile
        farm_size = float(profile.farm_size_acres) if profile.farm_size_acres else 0.0
        primary_crop = (profile.primary_crop or "").strip().lower()
    except Exception:
        farm_size = 0.0
        primary_crop = ""

    credit_score = int(request.GET.get("credit_score", 750))
    annual_income = float(request.GET.get("income", 200000))
    if "farm_size" in request.GET:
        try:
            farm_size = float(request.GET.get("farm_size"))
        except (TypeError, ValueError):
            pass
    if "crop" in request.GET:
        primary_crop = request.GET.get("crop").strip().lower()

    plans = LoanPlan.objects.filter(is_active=True)
    plans_with_eligibility = _build_loan_eligibility_list(
        plans, credit_score, farm_size, primary_crop, annual_income
    )

    if request.method == "POST":
        return _handle_loan_application_post(
            request, credit_score, LoanPlan, LoanApplication, LoanDocument
        )

    return render(
        request,
        "loan_center.html",
        {
            "plans": plans_with_eligibility,
            "credit_score": credit_score,
            "annual_income": annual_income,
            "farm_size": farm_size,
            "primary_crop": primary_crop,
            "NAV_ACTIVE": "loans",
        },
    )


@login_required(login_url="/login/")
def download_emi_pdf(request, pk):
    from datetime import datetime

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    app = get_object_or_404(LoanApplication, id=pk)

    # Verify owner or staff
    if app.farmer != request.user and not request.user.is_staff:
        return HttpResponse("Unauthorized", status=403)

    # Get values for calculation
    principal = (
        float(app.approved_amount)
        if app.approved_amount
        else float(app.plan.max_amount)
    )
    tenure = int(app.approved_tenure_months) if app.approved_tenure_months else 12
    rate = (
        float(app.approved_interest_rate)
        if app.approved_interest_rate
        else float(app.plan.interest_rate)
    )

    r = rate / 12 / 100
    if r > 0:
        emi = (principal * r * ((1 + r) ** tenure)) / (((1 + r) ** tenure) - 1)
    else:
        emi = principal / tenure

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="EMI_Schedule_{app.tracking_id}.pdf"'
    )

    doc = SimpleDocTemplate(
        response,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=24,
        textColor=colors.HexColor("#115E59"),
        spaceAfter=15,
    )
    normal_style = styles["Normal"]
    bold_style = ParagraphStyle(
        "BoldStyle", parent=normal_style, fontName="Helvetica-Bold"
    )
    header_style = ParagraphStyle(
        "HeaderStyle",
        parent=normal_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story.append(Paragraph(f"KisanMitra — Loan EMI Schedule", title_style))
    story.append(Paragraph(f"<b>Lender:</b> {app.plan.bank}", normal_style))
    story.append(Paragraph(f"<b>Category:</b> {app.plan.category}", normal_style))
    story.append(Paragraph(f"<b>Tracking ID:</b> {app.tracking_id}", normal_style))
    story.append(Paragraph(f"<b>Status:</b> {app.status}", normal_style))
    story.append(
        Paragraph(
            f"<b>Date Generated:</b> {datetime.now().strftime('%d %B %Y %H:%M')}",
            normal_style,
        )
    )
    story.append(Spacer(1, 15))

    summary_data = [
        [
            Paragraph("<b>Loan Amount</b>", normal_style),
            Paragraph(f"₹{principal:,.2f}", bold_style),
        ],
        [
            Paragraph("<b>Interest Rate</b>", normal_style),
            Paragraph(f"{rate:.2f}% p.a.", bold_style),
        ],
        [
            Paragraph("<b>Tenure (Months)</b>", normal_style),
            Paragraph(f"{tenure} Months", bold_style),
        ],
        [
            Paragraph("<b>Monthly Installment (EMI)</b>", normal_style),
            Paragraph(f"₹{emi:,.2f}", title_style),
        ],
    ]
    t_summary = Table(summary_data, colWidths=[200, 320])
    t_summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4FBF7")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#E6F4EA")),
            ]
        )
    )
    story.append(t_summary)
    story.append(Spacer(1, 20))

    table_data = [
        [
            Paragraph("<b>Month</b>", header_style),
            Paragraph("<b>Beginning Balance</b>", header_style),
            Paragraph("<b>EMI</b>", header_style),
            Paragraph("<b>Principal Component</b>", header_style),
            Paragraph("<b>Interest Component</b>", header_style),
            Paragraph("<b>Ending Balance</b>", header_style),
        ]
    ]

    balance = principal
    total_interest = 0

    for month in range(1, tenure + 1):
        interest_payment = balance * r
        principal_payment = emi - interest_payment
        ending_balance = balance - principal_payment
        if month == tenure:
            principal_payment = balance
            interest_payment = emi - principal_payment
            ending_balance = 0.0

        total_interest += interest_payment

        table_data.append(
            [
                Paragraph(str(month), normal_style),
                Paragraph(f"₹{balance:,.2f}", normal_style),
                Paragraph(f"₹{emi:,.2f}", normal_style),
                Paragraph(f"₹{principal_payment:,.2f}", normal_style),
                Paragraph(f"₹{interest_payment:,.2f}", normal_style),
                Paragraph(f"₹{max(0.0, ending_balance):,.2f}", normal_style),
            ]
        )
        balance = ending_balance

    t_schedule = Table(table_data, colWidths=[50, 100, 70, 100, 100, 100])
    t_schedule.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#115E59")),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ]
        )
    )

    story.append(
        Paragraph(
            f"Amortization Schedule Ledger (Total Interest: ₹{total_interest:,.2f})",
            ParagraphStyle(
                "Sub",
                parent=styles["Heading2"],
                spaceAfter=10,
                textColor=colors.HexColor("#115E59"),
            ),
        )
    )
    story.append(t_schedule)

    doc.build(story)
    return response


@login_required(login_url="/login/")
def insurance_center(request):
    from .models import InsuranceApplication, InsurancePlan

    # Seed default plans if empty
    if InsurancePlan.objects.filter(is_active=True).count() == 0:
        InsurancePlan.objects.create(
            provider="Agriculture Insurance Company of India (AIC)",
            name="Pradhan Mantri Fasal Bima Yojana (PMFBY)",
            premium_rate=2.00,
            coverage="Protects food crops, oilseeds, and pulses against drought, dry spells, flood, inundation, pests, landslides, natural fire, lightning, storm, hailstorm, and cyclone.",
            benefits="Sum insured up to ₹1,00,000 per hectare. Farmer pays only 2% premium for Kharif and 1.5% for Rabi, remaining is subsidized by the government.",
            eligibility="All land-owning and tenant farmers cultivating notified crops in notified areas.",
            claim_process="Farmers must report crop loss within 72 hours of occurrence to the insurance agent or bank.",
            category="crop",
            is_active=True,
        )
        InsurancePlan.objects.create(
            provider="HDFC ERGO General Insurance Co.",
            name="Weather Based Crop Insurance Scheme (WBCIS)",
            premium_rate=1.50,
            coverage="Provides coverage against adverse weather parameters such as temperature, frost, relative humidity, wind speed, deficit rainfall, and excess rainfall.",
            benefits="Fast payouts based directly on automated weather station reports without waiting for manual crop yield estimation.",
            eligibility="Open to all farmers cultivating major commercial and cereal crops in selected districts.",
            claim_process="Payouts are automatically computed and disbursed based on weather data reports.",
            category="weather",
            is_active=True,
        )
        InsurancePlan.objects.create(
            provider="National Insurance Company",
            name="Unified Horticultural Crop Cover (UHCC)",
            premium_rate=5.00,
            coverage="Protects high-value horticultural crops (Tomato, Onion, Potato, Mango, Banana) against localized calamities and pest outbreaks.",
            benefits="Sum insured up to ₹2,50,000 per hectare. Subsidized commercial premium rate.",
            eligibility="Farmers cultivating registered horticultural/vegetable crops.",
            claim_process="Damage assessment by agricultural officer following photo and GPS verification.",
            category="horticultural",
            is_active=True,
        )
        InsurancePlan.objects.create(
            provider="Reliance General Insurance",
            name="Pashu Dhan Bima Yojana (Livestock Insurance)",
            premium_rate=3.00,
            coverage="Provides financial protection against loss of cattle, sheep, goat, and pigs due to disease, accident, natural calamities, or transit.",
            benefits="Sum insured up to ₹50,000 per animal. Subsidized premium rates for SC/ST and BPL farmers.",
            eligibility="All livestock owners owning healthy, tagged animals certified by a veterinary officer.",
            claim_process="Submission of death certificate from a licensed veterinary doctor and original tag within 15 days.",
            category="livestock",
            is_active=True,
        )

    # Load crop plans
    plans = InsurancePlan.objects.filter(category="crop", is_active=True)

    # Load other plans with search & filter
    other_search = request.GET.get("other_search", "").strip()
    other_category = request.GET.get("other_category", "").strip()

    other_plans = InsurancePlan.objects.filter(
        category__in=["weather", "horticultural", "livestock", "other"], is_active=True
    )
    if other_search:
        other_plans = other_plans.filter(
            Q(name__icontains=other_search)
            | Q(provider__icontains=other_search)
            | Q(coverage__icontains=other_search)
        )
    if other_category and other_category != "all":
        other_plans = other_plans.filter(category=other_category)

    # Active/Approved policies for filing claims
    active_policies = InsuranceApplication.objects.filter(
        farmer=request.user, status="Approved"
    )

    if request.method == "POST":
        plan_id = request.POST.get("plan_id")
        plan = get_object_or_404(InsurancePlan, id=plan_id)

        tracking_id = str(uuid.uuid4())[:8].upper()
        InsuranceApplication.objects.create(
            farmer=request.user, plan=plan, tracking_id=tracking_id, status="Pending"
        )

        Notification.objects.create(
            user=request.user,
            title="Insurance Applied Successfully",
            message=f"Applied for {plan.name}. Tracking ID: {tracking_id}. Please wait for verification.",
            category="scheme",
        )
        messages.success(
            request, f"Insurance application submitted! Tracking ID: {tracking_id}"
        )
        return redirect("unified_orders")

    return render(
        request,
        "insurance_center.html",
        {
            "plans": plans,
            "other_plans": other_plans,
            "active_policies": active_policies,
            "other_search": other_search,
            "other_category": other_category,
            "NAV_ACTIVE": "insurance",
            "tab": request.GET.get("tab", "crop"),
        },
    )


@login_required(login_url="/login/")
def file_insurance_claim(request):
    from .models import ClaimImage, InsuranceApplication, InsuranceClaim

    if request.method != "POST":
        return HttpResponse("Method Not Allowed", status=405)

    policy_id = request.POST.get("policy_id")
    date_str = request.POST.get("date_of_damage")
    lat_str = request.POST.get("latitude")
    lon_str = request.POST.get("longitude")
    description = request.POST.get("description", "").strip()

    if not policy_id or not date_str or not lat_str or not lon_str or not description:
        messages.error(request, "All fields are required to file a crop damage claim.")
        return redirect("insurance_center")

    policy = get_object_or_404(InsuranceApplication, id=policy_id, farmer=request.user)

    try:
        lat = float(lat_str)
        lon = float(lon_str)
    except ValueError:
        messages.error(request, "Invalid coordinates provided.")
        return redirect("insurance_center")

    try:
        from datetime import datetime

        date_of_damage = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        messages.error(request, "Invalid date format.")
        return redirect("insurance_center")

    claim = InsuranceClaim.objects.create(
        application=policy,
        farmer=request.user,
        date_of_damage=date_of_damage,
        latitude=lat,
        longitude=lon,
        description=description,
        status="Submitted",
    )

    # Save multiple images
    uploaded_images = request.FILES.getlist("claim_images")
    for img_file in uploaded_images:
        ClaimImage.objects.create(claim=claim, image=img_file)

    Notification.objects.create(
        user=request.user,
        title="Crop Damage Claim Filed",
        message=f"Claim submitted for policy #{policy.tracking_id}. Damage Date: {date_of_damage}. Status: Submitted.",
        category="scheme",
    )

    messages.success(
        request, f"Crop damage claim filed successfully! Claim ID: #{claim.id}."
    )
    return redirect("unified_orders")


@login_required(login_url="/login/")
def download_policy_pdf(request, pk):
    from datetime import datetime

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    app = get_object_or_404(InsuranceApplication, id=pk)

    if app.farmer != request.user and not request.user.is_staff:
        return HttpResponse("Unauthorized", status=403)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="Policy_Certificate_{app.tracking_id}.pdf"'
    )

    doc = SimpleDocTemplate(
        response,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    story = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "PolicyTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=colors.HexColor("#0F766E"),
        spaceAfter=10,
    )
    normal_style = styles["Normal"]
    bold_style = ParagraphStyle(
        "PolicyBold", parent=normal_style, fontName="Helvetica-Bold"
    )
    header_style = ParagraphStyle(
        "PolicyHeader",
        parent=normal_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story.append(
        Paragraph(f"KisanMitra National Crop Insurance Certificate", title_style)
    )
    story.append(
        Paragraph(
            f"<b>Policy Number / Tracking ID:</b> {app.tracking_id}", normal_style
        )
    )
    story.append(
        Paragraph(
            f"<b>Certificate Issue Date:</b> {app.created_at.strftime('%d %B %Y')}",
            normal_style,
        )
    )
    story.append(Paragraph(f"<b>Policy Status:</b> {app.status}", normal_style))
    story.append(Spacer(1, 20))

    summary_data = [
        [
            Paragraph("<b>Insured Farmer Name</b>", normal_style),
            Paragraph(app.farmer.get_full_name() or app.farmer.username, bold_style),
        ],
        [
            Paragraph("<b>Insurance Scheme</b>", normal_style),
            Paragraph(app.plan.name, bold_style),
        ],
        [
            Paragraph("<b>Underwriter / Provider</b>", normal_style),
            Paragraph(app.plan.provider, bold_style),
        ],
        [
            Paragraph("<b>Premium Rate</b>", normal_style),
            Paragraph(f"{app.plan.premium_rate}% of Sum Insured", bold_style),
        ],
        [
            Paragraph("<b>Premium Paid (Farmer's Share)</b>", normal_style),
            Paragraph("₹2,000.00 (Subsidized by Central & State Govt)", bold_style),
        ],
        [
            Paragraph("<b>Sum Insured Value</b>", normal_style),
            Paragraph("₹1,00,000.00 (Max Coverage)", bold_style),
        ],
    ]
    t_summary = Table(summary_data, colWidths=[200, 320])
    t_summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDFA")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCFBF1")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(t_summary)
    story.append(Spacer(1, 20))

    cov_data = [
        [
            Paragraph("<b>Covered Risks</b>", header_style),
            Paragraph("<b>Terms and Benefits</b>", header_style),
        ],
        [
            Paragraph(app.plan.coverage, normal_style),
            Paragraph(app.plan.benefits, normal_style),
        ],
    ]
    t_cov = Table(cov_data, colWidths=[250, 270])
    t_cov.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ]
        )
    )
    story.append(t_cov)
    story.append(Spacer(1, 40))

    sig_data = [
        [
            Paragraph("Authorized Underwriter Signature", normal_style),
            Paragraph("KisanMitra Scheme Seal", normal_style),
        ],
        [
            Paragraph("<b>Agriculture Insurance Co. (AIC)</b>", bold_style),
            Paragraph("[ DIGITAL VERIFIED ]", bold_style),
        ],
    ]
    t_sig = Table(sig_data, colWidths=[260, 260])
    t_sig.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t_sig)

    doc.build(story)
    return response


# 6. DIGITAL WALLET


@login_required(login_url="/login/")
def wallet_dashboard(request):
    import decimal

    from django.core.paginator import Paginator
    from django.db.models import Q

    from .models import Wallet, WalletTransaction

    wallet, created = Wallet.objects.get_or_create(user=request.user)
    has_pin = bool(wallet.pin_hash)

    # Search and Filter
    q = request.GET.get("q", "").strip()
    t_type = request.GET.get("type", "").strip()

    transactions = wallet.transactions.all().order_by("-created_at")
    if q:
        transactions = transactions.filter(
            Q(description__icontains=q)
            | Q(recipient_username__icontains=q)
            | Q(sender_username__icontains=q)
        )
    if t_type:
        transactions = transactions.filter(transaction_type=t_type)

    # Pagination
    paginator = Paginator(transactions, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Handle deposit POST
    if request.method == "POST":
        amount_str = request.POST.get("amount")
        desc = request.POST.get("description", "").strip() or "Deposit via Razorpay"
        razorpay_payment_id = request.POST.get("razorpay_payment_id", "")

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except (TypeError, ValueError):
            messages.error(request, "Please enter a valid deposit amount.")
            return redirect("wallet_dashboard")

        with transaction.atomic():
            wallet.virtual_balance += decimal.Decimal(amount)
            wallet.save()

            # Check rewards: 1 point per ₹100 deposit
            points_gained = int(amount // 100)
            if points_gained > 0:
                wallet.reward_points += points_gained
                wallet.save()
                from .models import RewardPointDetail

                RewardPointDetail.objects.create(
                    user=request.user,
                    points=points_gained,
                    reason=f"Reward points for deposit of ₹{amount}",
                )

            payment_desc = desc
            if razorpay_payment_id:
                payment_desc += f" (Ref: {razorpay_payment_id})"
            else:
                payment_desc += " (Sandbox)"

            WalletTransaction.objects.create(
                wallet=wallet,
                amount=amount,
                transaction_type="Credit",
                description=payment_desc,
            )

        messages.success(
            request, f"₹{amount} added to wallet! Earned {points_gained} reward points."
        )
        return redirect("wallet_dashboard")

    return render(
        request,
        "wallet_dashboard.html",
        {
            "wallet": wallet,
            "transactions": page_obj,
            "has_pin": has_pin,
            "q": q,
            "t_type": t_type,
            "NAV_ACTIVE": "wallet",
        },
    )


@login_required(login_url="/login/")
def wallet_set_pin(request):
    from django.contrib.auth.hashers import make_password

    from .models import Wallet

    if request.method == "POST":
        pin = request.POST.get("pin", "").strip()
        confirm_pin = request.POST.get("confirm_pin", "").strip()

        if not pin or len(pin) != 4 or not pin.isdigit():
            messages.error(request, "Security PIN must be exactly 4 digits.")
            return redirect("wallet_dashboard")
        if pin != confirm_pin:
            messages.error(request, "PINs do not match.")
            return redirect("wallet_dashboard")

        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        wallet.pin_hash = make_password(pin)
        wallet.save()
        messages.success(request, "Security PIN has been successfully configured!")
    return redirect("wallet_dashboard")


@login_required(login_url="/login/")
def wallet_withdraw(request):
    import decimal

    from django.contrib.auth.hashers import check_password

    from .models import Wallet, WalletTransaction

    if request.method == "POST":
        amount_str = request.POST.get("amount")
        pin = request.POST.get("pin", "").strip()
        bank_acc = request.POST.get("bank_account", "").strip()

        if not amount_str or not pin or not bank_acc:
            messages.error(request, "All fields are required for withdrawal.")
            return redirect("wallet_dashboard")

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            messages.error(request, "Invalid withdrawal amount.")
            return redirect("wallet_dashboard")

        wallet = get_object_or_404(Wallet, user=request.user)

        # Verify PIN
        if not wallet.pin_hash or not check_password(pin, wallet.pin_hash):
            messages.error(request, "Incorrect Security PIN. Withdrawal declined.")
            return redirect("wallet_dashboard")

        # Verify Balance
        if wallet.virtual_balance < amount:
            messages.error(request, "Insufficient balance in wallet.")
            return redirect("wallet_dashboard")

        with transaction.atomic():
            wallet.virtual_balance -= decimal.Decimal(amount)
            wallet.save()

            WalletTransaction.objects.create(
                wallet=wallet,
                amount=amount,
                transaction_type="Debit",
                description=f"Withdrawal to Bank A/C: ****{bank_acc[-4:]}",
            )

        messages.success(request, f"₹{amount} withdrawn successfully to bank account.")
    return redirect("wallet_dashboard")


@login_required(login_url="/login/")
def wallet_transfer(request):
    import decimal

    from django.contrib.auth.hashers import check_password

    from .models import Wallet, WalletTransaction

    if request.method == "POST":
        target_username = request.POST.get("recipient", "").strip()
        amount_str = request.POST.get("amount")
        pin = request.POST.get("pin", "").strip()
        desc = request.POST.get("description", "").strip() or "P2P Transfer"

        if not target_username or not amount_str or not pin:
            messages.error(request, "Recipient, amount, and PIN are required.")
            return redirect("wallet_dashboard")

        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError()
        except ValueError:
            messages.error(request, "Invalid transfer amount.")
            return redirect("wallet_dashboard")

        target_user = User.objects.filter(username=target_username).first()
        if not target_user:
            messages.error(
                request, f"Recipient username '{target_username}' not found."
            )
            return redirect("wallet_dashboard")

        if target_user == request.user:
            messages.error(request, "Cannot transfer funds to your own account.")
            return redirect("wallet_dashboard")

        sender_wallet = get_object_or_404(Wallet, user=request.user)

        # Verify PIN
        if not sender_wallet.pin_hash or not check_password(
            pin, sender_wallet.pin_hash
        ):
            messages.error(request, "Incorrect Security PIN. Transfer declined.")
            return redirect("wallet_dashboard")

        # Verify Balance
        if sender_wallet.virtual_balance < amount:
            messages.error(request, "Insufficient wallet balance.")
            return redirect("wallet_dashboard")

        recipient_wallet, _ = Wallet.objects.get_or_create(user=target_user)

        with transaction.atomic():
            sender_wallet.virtual_balance -= decimal.Decimal(amount)
            sender_wallet.save()

            recipient_wallet.virtual_balance += decimal.Decimal(amount)
            recipient_wallet.save()

            WalletTransaction.objects.create(
                wallet=sender_wallet,
                amount=amount,
                transaction_type="Debit",
                description=desc,
                recipient_username=target_username,
            )
            WalletTransaction.objects.create(
                wallet=recipient_wallet,
                amount=amount,
                transaction_type="Credit",
                description=desc,
                sender_username=request.user.username,
            )

            Notification.objects.create(
                user=target_user,
                title="Wallet Funds Received",
                message=f"Received ₹{amount} from {request.user.username}. Note: {desc}",
                category="wallet",
            )

        messages.success(
            request, f"Successfully transferred ₹{amount} to {target_username}."
        )
    return redirect("wallet_dashboard")


@login_required(login_url="/login/")
def wallet_redeem_rewards(request):
    import decimal

    from .models import Wallet, WalletTransaction

    if request.method == "POST":
        wallet = get_object_or_404(Wallet, user=request.user)
        points = wallet.reward_points

        if points < 10:
            messages.error(request, "Minimum 10 reward points required to redeem.")
            return redirect("wallet_dashboard")

        cashback = float(points) / 10.0

        with transaction.atomic():
            wallet.reward_points = 0
            wallet.virtual_balance += decimal.Decimal(cashback)
            wallet.save()

            WalletTransaction.objects.create(
                wallet=wallet,
                amount=cashback,
                transaction_type="Credit",
                description=f"Redeemed {points} reward points for cashback",
            )

        messages.success(
            request, f"Redeemed {points} points for ₹{cashback:.2f} cashback."
        )
    return redirect("wallet_dashboard")


@login_required(login_url="/login/")
def download_wallet_statement(request, fmt):
    import csv
    from datetime import datetime

    from .models import Wallet

    wallet = get_object_or_404(Wallet, user=request.user)
    transactions = wallet.transactions.all().order_by("-created_at")

    if fmt == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = (
            f'attachment; filename="Wallet_Statement_{request.user.username}.csv"'
        )

        writer = csv.writer(response)
        writer.writerow(
            [
                "Transaction ID",
                "Date & Time",
                "Type",
                "Amount (INR)",
                "Description",
                "P2P Detail",
            ]
        )

        for t in transactions:
            details = ""
            if t.recipient_username:
                details = f"To: {t.recipient_username}"
            elif t.sender_username:
                details = f"From: {t.sender_username}"
            writer.writerow(
                [
                    t.id,
                    t.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    t.transaction_type,
                    t.amount,
                    t.description,
                    details,
                ]
            )
        return response

    elif fmt == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )

        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="Wallet_Statement_{request.user.username}.pdf"'
        )

        doc = SimpleDocTemplate(
            response,
            pagesize=letter,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36,
        )
        story = []

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "StatementTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=22,
            textColor=colors.HexColor("#0F766E"),
            spaceAfter=15,
        )
        normal_style = styles["Normal"]
        header_style = ParagraphStyle(
            "StatementHeader",
            parent=normal_style,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )

        story.append(
            Paragraph(f"KisanMitra Wallet Transaction Ledger Statement", title_style)
        )
        story.append(
            Paragraph(
                f"<b>Account Holder:</b> {request.user.get_full_name() or request.user.username}",
                normal_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>Current Balance:</b> ₹{wallet.virtual_balance:,.2f}", normal_style
            )
        )
        story.append(
            Paragraph(
                f"<b>Statement Generation:</b> {datetime.now().strftime('%d %B %Y %H:%M')}",
                normal_style,
            )
        )
        story.append(Spacer(1, 15))

        table_data = [
            [
                Paragraph("<b>Date & Time</b>", header_style),
                Paragraph("<b>Type</b>", header_style),
                Paragraph("<b>Amount (INR)</b>", header_style),
                Paragraph("<b>Description & Details</b>", header_style),
            ]
        ]

        for t in transactions:
            details = t.description
            if t.recipient_username:
                details += f" (Recipient: {t.recipient_username})"
            elif t.sender_username:
                details += f" (Sender: {t.sender_username})"

            table_data.append(
                [
                    Paragraph(t.created_at.strftime("%Y-%m-%d %H:%M"), normal_style),
                    Paragraph(t.transaction_type, normal_style),
                    Paragraph(f"₹{t.amount:,.2f}", normal_style),
                    Paragraph(details, normal_style),
                ]
            )

        t_ledger = Table(table_data, colWidths=[110, 70, 90, 250])
        t_ledger.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ]
            )
        )

        story.append(t_ledger)
        doc.build(story)
        return response

    return HttpResponse("Invalid Format", status=400)


# 7. UNIFIED ORDER HISTORY


@login_required(login_url="/login/")
def unified_orders(request):
    market_orders = MarketListing.objects.filter(
        seller=request.user
    ) | MarketListing.objects.filter(purchases__buyer=request.user)
    market_orders = market_orders.distinct().order_by("-created_at")

    rentals = (
        RentalBooking.objects.filter(
            Q(renter=request.user) | Q(equipment__owner=request.user)
        )
        .distinct()
        .order_by("-created_at")
    )
    loans = LoanApplication.objects.filter(farmer=request.user).order_by("-created_at")
    insurances = InsuranceApplication.objects.filter(farmer=request.user).order_by(
        "-created_at"
    )
    consultations = (
        Consultation.objects.filter(Q(farmer=request.user) | Q(expert=request.user))
        .distinct()
        .order_by("-created_at")
    )

    return render(
        request,
        "unified_orders.html",
        {
            "market_orders": market_orders,
            "rentals": rentals,
            "loans": loans,
            "insurances": insurances,
            "consultations": consultations,
            "NAV_ACTIVE": "orders",
        },
    )


# 8. NOTIFICATIONS AJAX AND PAGE


@login_required(login_url="/login/")
def api_unread_notifications(request):
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({"unread_count": count})


@login_required(login_url="/login/")
def notifications_page(request):
    notifications = Notification.objects.filter(user=request.user).order_by(
        "-created_at"
    )
    return render(request, "notifications.html", {"notifications": notifications})


@login_required(login_url="/login/")
def mark_notification_read(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.is_read = True
    notif.save()
    return JsonResponse({"success": True})


@login_required(login_url="/login/")
def mark_all_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    messages.success(request, "All notifications marked as read.")
    return redirect("notifications_page")


@login_required(login_url="/login/")
def delete_notification(request, pk):
    notif = get_object_or_404(Notification, pk=pk, user=request.user)
    notif.delete()
    return JsonResponse({"success": True})


# 9. ENTERPRISE ADMIN DASHBOARD


@staff_member_required(login_url="/login/")
def enterprise_admin_dashboard(request):
    # Retrieve real aggregate stats
    total_sales = MarketPurchase.objects.aggregate(total=Sum("price"))["total"] or 0.00
    total_rentals = (
        RentalBooking.objects.filter(status="Approved").aggregate(
            total=Sum("total_price")
        )["total"]
        or 0.00
    )

    # Registrations by month / chart stats
    months = [
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    monthly_sales = [0] * 12
    purchases = MarketPurchase.objects.filter(created_at__year=timezone.now().year)
    for p in purchases:
        monthly_sales[p.created_at.month - 1] += float(p.price)

    stats = {
        "users": User.objects.count(),
        "listings": MarketListing.objects.count(),
        "equipment": Equipment.objects.count(),
        "consultations": Consultation.objects.count(),
        "loans": LoanApplication.objects.count(),
        "insurance": InsuranceApplication.objects.count(),
        "total_sales": total_sales,
        "total_rentals": total_rentals,
        "monthly_sales": monthly_sales,
        "months": months,
    }
    # Fetch list of pending/active loans, insurances, and claims for the admin list
    from .models import InsuranceApplication, InsuranceClaim, LoanApplication

    loans_list = LoanApplication.objects.all().order_by("-created_at")
    insurances_list = InsuranceApplication.objects.all().order_by("-created_at")
    claims_list = InsuranceClaim.objects.all().order_by("-created_at")

    return render(
        request,
        "enterprise_admin.html",
        {
            "stats": stats,
            "loans": loans_list,
            "insurances": insurances_list,
            "claims": claims_list,
        },
    )


@staff_member_required(login_url="/login/")
def admin_update_loan_status(request, pk):
    from .models import LoanApplication

    if request.method == "POST":
        app = get_object_or_404(LoanApplication, id=pk)
        new_status = request.POST.get("status")
        app.status = new_status

        # If approved, set dummy approval details
        if new_status == "Approved":
            app.approved_amount = app.plan.max_amount
            app.approved_interest_rate = app.plan.interest_rate
            app.approved_tenure_months = 12
        app.save()

        Notification.objects.create(
            user=app.farmer,
            title="Loan Status Updated",
            message=f"Your application status for {app.plan.bank} loan has been updated to: {new_status}.",
            category="scheme",
        )
        messages.success(
            request,
            f"Loan Application #{app.tracking_id} status updated to {new_status}.",
        )
    return redirect("enterprise_admin_dashboard")


@staff_member_required(login_url="/login/")
def admin_update_insurance_status(request, pk):
    from .models import InsuranceApplication

    if request.method == "POST":
        app = get_object_or_404(InsuranceApplication, id=pk)
        new_status = request.POST.get("status")
        app.status = new_status
        app.save()

        Notification.objects.create(
            user=app.farmer,
            title="Insurance Status Updated",
            message=f"Your policy application for {app.plan.name} status updated to: {new_status}.",
            category="scheme",
        )
        messages.success(
            request,
            f"Insurance Application #{app.tracking_id} status updated to {new_status}.",
        )
    return redirect("enterprise_admin_dashboard")


@staff_member_required(login_url="/login/")
def admin_update_claim_status(request, pk):
    from .models import InsuranceClaim

    if request.method == "POST":
        claim = get_object_or_404(InsuranceClaim, id=pk)
        new_status = request.POST.get("status")
        notes = request.POST.get("notes", "")
        payout = request.POST.get("payout_amount", 0.00)

        claim.status = new_status
        claim.expert_notes = notes
        if payout:
            claim.payout_amount = float(payout)

        claim.save()

        # If settled, credit payout to farmer's wallet
        if new_status == "Settled" and claim.payout_amount > 0:
            from .models import Wallet, WalletTransaction

            wallet, _ = Wallet.objects.get_or_create(user=claim.farmer)
            wallet.virtual_balance += claim.payout_amount
            wallet.save()

            WalletTransaction.objects.create(
                wallet=wallet,
                amount=claim.payout_amount,
                transaction_type="Refund",
                description=f"Insurance Claim #{claim.id} settlement payout.",
            )

        Notification.objects.create(
            user=claim.farmer,
            title="Insurance Claim Updated",
            message=f"Your crop damage claim #{claim.id} status updated to: {new_status}. Notes: {notes}.",
            category="scheme",
        )
        messages.success(request, f"Claim #{claim.id} updated successfully.")
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def api_status(request):
    """GET /api/status/ — which integrations are configured (no secrets exposed)."""
    import os

    from django.conf import settings as dj_settings

    def configured(name):
        return bool(os.getenv(name) or getattr(dj_settings, name, ""))

    return JsonResponse(
        {
            "openweather": configured("OPENWEATHER_API_KEY"),
            "weather_live": True,
            "weather_note": (
                "OpenWeatherMap"
                if configured("OPENWEATHER_API_KEY")
                else "Open-Meteo (no key required)"
            ),
            "agmarknet": configured("AGMARKNET_API_KEY"),
            "market_cache": Path(
                settings.BASE_DIR / "agro" / "data" / "mandi_live_cache.json"
            ).exists(),
            "market_note": (
                "data.gov.in live"
                if configured("AGMARKNET_API_KEY")
                else "sample or cached mandi data until AGMARKNET_API_KEY is set"
            ),
            "gemini": configured("GEMINI_API_KEY"),
            "gemini_key_snippet": (
                f"{key[:8]}...{key[-6:]}"
                if (
                    key := (
                        os.getenv("GEMINI_API_KEY")
                        or getattr(dj_settings, "GEMINI_API_KEY", "")
                    )
                )
                else "none"
            ),
            "openai": configured("OPENAI_API_KEY"),
            "chat_note": (
                "Gemini/OpenAI live"
                if configured("GEMINI_API_KEY") or configured("OPENAI_API_KEY")
                else "keyword assistant until GEMINI_API_KEY is set"
            ),
            "twilio": configured("TWILIO_ACCOUNT_SID"),
            "language": getattr(request, "LANGUAGE_CODE", "en"),
        }
    )


def page_not_found(request, exception):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)


@login_required(login_url="/login/")
def yield_prediction_page(request):
    """Renders the Yield and Profit Prediction form page."""
    try:
        profile = request.user.farmer_profile
    except FarmerProfile.DoesNotExist:
        profile = None
    return render(
        request,
        "yield_prediction.html",
        {"profile": profile, "NAV_ACTIVE": "yield_prediction"},
    )


@login_required(login_url="/login/")
def api_yield_prediction(request):
    """POST /api/yield-prediction/ — Calculates and stores forecast metrics."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    from .services.yield_prediction import (
        calculate_yield_and_profit,
        get_prediction_recommendations,
    )

    try:
        outputs = calculate_yield_and_profit(data)
        recommendations = get_prediction_recommendations(data, outputs)
        outputs["recommendations"] = recommendations
        try:
            from .models import YieldPredictionHistory

            YieldPredictionHistory.objects.create(
                user=request.user,
                crop_type=data.get("crop_type", "Wheat"),
                farm_size_acres=float(data.get("farm_size", 1.0)),
                soil_type=data.get("soil_type", "loamy"),
                season=data.get("season", "winter"),
                rainfall=float(data.get("rainfall", 500)),
                temperature=float(data.get("temperature", 25)),
                seed_cost=float(data.get("seed_cost", 0)),
                fertilizer_cost=float(data.get("fertilizer_cost", 0)),
                labor_cost=float(data.get("labor_cost", 0)),
                expected_yield_tonnes=outputs["expected_yield"],
                estimated_revenue=outputs["estimated_revenue"],
                estimated_expenses=outputs["estimated_expenses"],
                estimated_profit=outputs["estimated_profit"],
                profit_margin_percent=outputs["profit_margin"],
                recommendations=recommendations,
            )
        except Exception as db_exc:
            import logging

            logging.getLogger(__name__).warning(
                f"Database write failed for YieldPredictionHistory: {db_exc}"
            )

        return JsonResponse(outputs)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@login_required(login_url="/login/")
def scheme_eligibility_page(request):
    """Renders the Scheme Eligibility Checker form page."""
    try:
        profile = request.user.farmer_profile
    except FarmerProfile.DoesNotExist:
        profile = None
    return render(
        request,
        "scheme_eligibility.html",
        {"profile": profile, "NAV_ACTIVE": "scheme_eligibility"},
    )


@login_required(login_url="/login/")
def api_scheme_eligibility(request):
    """POST /api/schemes/eligibility/ — Calculates user scheme matches and scores."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        data = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    from .services.scheme_matcher import calculate_eligibility_scores

    try:
        results = calculate_eligibility_scores(data)

        # Check if each matched scheme is in the user's FavoriteScheme list
        try:
            fav_ids = set(
                FavoriteScheme.objects.filter(user=request.user).values_list(
                    "scheme_id", flat=True
                )
            )
        except Exception:
            fav_ids = set()
        for r in results:
            r["is_favorite"] = r["scheme_id"] in fav_ids

        return JsonResponse({"schemes": results, "count": len(results)})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


@login_required(login_url="/login/")
def toggle_favorite_scheme(request):
    """POST /api/schemes/favorite/ — Toggles a scheme as a user favorite."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        payload = json.loads(request.body or "{}")
        scheme_id = payload.get("scheme_id", "").strip()
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    if not scheme_id:
        return JsonResponse({"error": "scheme_id is required"}, status=400)

    try:
        fav = FavoriteScheme.objects.filter(user=request.user, scheme_id=scheme_id)
        if fav.exists():
            fav.delete()
            is_favorite = False
        else:
            FavoriteScheme.objects.create(user=request.user, scheme_id=scheme_id)
            is_favorite = True
    except Exception as e:
        return JsonResponse(
            {"error": f"Database error: {e}. Please run migrations."}, status=503
        )

    return JsonResponse({"scheme_id": scheme_id, "is_favorite": is_favorite})


from .forms import SavedLocationForm


@login_required(login_url="/login/")
def add_saved_location(request):
    if request.method == "POST":
        form = SavedLocationForm(request.POST)
        if form.is_valid():
            loc = form.save(commit=False)
            loc.user = request.user

            # Geocode if lat/lon are missing
            if not loc.latitude or not loc.longitude:
                try:
                    from .services.weather import _geocode_open_meteo

                    lat, lon, name = _geocode_open_meteo(loc.name)
                    loc.latitude = lat
                    loc.longitude = lon
                    loc.name = name
                except Exception:
                    pass

            # If set to default/favorite, reset others
            if loc.is_favorite:
                SavedLocation.objects.filter(user=request.user).update(
                    is_favorite=False
                )

            loc.save()
            messages.success(request, f"Location '{loc.name}' saved successfully.")
        else:
            messages.error(request, "Failed to save location. Check your inputs.")
    return redirect("weather_page")


@login_required(login_url="/login/")
def edit_saved_location(request, pk):
    loc = get_object_or_404(SavedLocation, pk=pk, user=request.user)
    if request.method == "POST":
        form = SavedLocationForm(request.POST, instance=loc)
        if form.is_valid():
            updated_loc = form.save(commit=False)
            if updated_loc.is_favorite:
                SavedLocation.objects.filter(user=request.user).update(
                    is_favorite=False
                )
            updated_loc.save()
            messages.success(
                request, f"Location '{updated_loc.name}' updated successfully."
            )
        else:
            messages.error(request, "Failed to update location.")
    return redirect("weather_page")


@login_required(login_url="/login/")
def delete_saved_location(request, pk):
    loc = get_object_or_404(SavedLocation, pk=pk, user=request.user)
    loc.delete()
    messages.success(request, "Saved location deleted.")
    return redirect("weather_page")


@login_required(login_url="/login/")
def set_default_location(request, pk):
    loc = get_object_or_404(SavedLocation, pk=pk, user=request.user)
    SavedLocation.objects.filter(user=request.user).update(is_favorite=False)
    loc.is_favorite = True
    loc.save()
    messages.success(request, f"'{loc.name}' set as default location.")
    return redirect("weather_page")


@login_required(login_url="/login/")
def delete_weather_alert(request, pk):
    alert = get_object_or_404(WeatherAlert, pk=pk, user=request.user)
    alert.delete()
    messages.success(request, "Alert deleted from history.")
    return redirect("weather_page")


@login_required(login_url="/login/")
def mark_weather_alert_read(request, pk):
    alert = get_object_or_404(WeatherAlert, pk=pk, user=request.user)
    alert.is_read = True
    alert.save()
    return JsonResponse({"success": True})


def pricing_view(request):
    return render(request, "pricing.html")


def privacy_view(request):
    return render(request, "privacy.html")


def terms_view(request):
    return render(request, "terms.html")


def about_view(request):
    return render(request, "about.html")


def how_it_works_view(request):
    return render(request, "how_it_works.html")


def contact_view(request):
    if request.method == "POST":
        messages.success(request, "Your message has been sent successfully!")
        return redirect("home")
    return render(request, "contact.html")


# MARKETPLACE CART & CHECKOUT VIEWS


@login_required(login_url="/login/")
def marketplace_cart(request):
    cart_items = CartItem.objects.filter(user=request.user).select_related("listing")
    subtotal = sum(item.total_price for item in cart_items)
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    return render(
        request,
        "marketplace_cart.html",
        {
            "cart_items": cart_items,
            "subtotal": subtotal,
            "total": subtotal,
            "wallet": wallet,
            "wallet_balance": wallet.virtual_balance,
            "NAV_ACTIVE": "marketplace",
        },
    )


@login_required(login_url="/login/")
def cart_add(request, pk):
    listing = get_object_or_404(MarketListing, pk=pk, status="Available")
    if listing.seller == request.user:
        messages.error(request, "You cannot add your own listing to the cart.")
        return redirect("marketplace_detail", pk=pk)

    if listing.stock <= 0:
        messages.error(request, "This crop produce is currently out of stock.")
        return redirect("marketplace_detail", pk=pk)

    qty = int(request.POST.get("quantity", 1))
    if qty < 1:
        qty = 1
    if qty > listing.stock:
        qty = listing.stock

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user, listing=listing
    )
    if not created:
        cart_item.quantity = min(cart_item.quantity + qty, listing.stock)
    else:
        cart_item.quantity = qty
    cart_item.save()

    messages.success(request, f"Added {qty} × {listing.crop_name} to your cart.")
    return redirect("marketplace_cart")


@login_required(login_url="/login/")
def cart_remove(request, pk):
    cart_item = get_object_or_404(CartItem, pk=pk, user=request.user)
    cart_item.delete()
    messages.success(request, "Item removed from cart.")
    return redirect("marketplace_cart")


@login_required(login_url="/login/")
def cart_update(request, pk):
    cart_item = get_object_or_404(CartItem, pk=pk, user=request.user)
    qty = int(request.POST.get("quantity", 1))
    if qty < 1:
        cart_item.delete()
        messages.info(request, "Item removed from cart.")
    else:
        max_qty = cart_item.listing.stock
        if max_qty <= 0:
            cart_item.delete()
            messages.error(
                request,
                f"'{cart_item.listing.crop_name}' is out of stock and was removed from your cart.",
            )
        else:
            cart_item.quantity = min(qty, max_qty)
            cart_item.save()
            messages.success(request, "Cart updated.")
    return redirect("marketplace_cart")


def _build_checkout_items(request, buy_now):
    """Build checkout item summary from either a direct buy-now request or the user's cart."""
    if buy_now:
        listing_id = request.GET.get("listing_id") or request.POST.get("listing_id")
        listing = get_object_or_404(MarketListing, pk=listing_id)
        if listing.status != "Available" or listing.stock <= 0:
            messages.error(request, "This listing is no longer available.")
            return None, None, None, None, redirect("marketplace_list")
        if listing.seller == request.user:
            messages.error(request, "You cannot buy your own listing.")
            return None, None, None, None, redirect("marketplace_detail", pk=listing.pk)

        qty = int(request.GET.get("quantity") or request.POST.get("quantity") or 1)
        qty = max(1, min(qty, listing.stock))
        subtotal = listing.price * qty
        items_summary = [
            {
                "listing": listing,
                "quantity": qty,
                "total_price": subtotal,
            }
        ]
        return items_summary, subtotal, listing_id, qty, None

    cart_items = CartItem.objects.filter(user=request.user).select_related("listing")
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return None, None, None, None, redirect("marketplace_cart")

    items_summary = [
        {
            "listing": item.listing,
            "quantity": item.quantity,
            "total_price": item.total_price,
        }
        for item in cart_items
    ]
    subtotal = sum(item["total_price"] for item in items_summary)
    return items_summary, subtotal, None, None, None


def _process_checkout_order(
    request, wallet, items_summary, subtotal, buy_now, shipping_address, payment_method
):
    """Lock inventory rows, debit buyer wallet if needed, create order, and notify both parties."""
    import uuid

    with transaction.atomic():
        reloaded_items = []
        for item in items_summary:
            reloaded_listing = MarketListing.objects.select_for_update().get(
                pk=item["listing"].pk
            )
            if reloaded_listing.stock < item["quantity"]:
                messages.error(
                    request,
                    f"Only {reloaded_listing.stock} units of '{reloaded_listing.crop_name}' are available. Please adjust quantity.",
                )
                return None
            reloaded_items.append(
                {
                    "listing": reloaded_listing,
                    "quantity": item["quantity"],
                    "price": reloaded_listing.price,
                }
            )

        if payment_method == "Wallet" and wallet.virtual_balance < subtotal:
            messages.error(
                request,
                f"Insufficient wallet balance. You need ₹{subtotal} but have ₹{wallet.virtual_balance}.",
            )
            return None

        tracking_id = "ORD-" + str(uuid.uuid4())[:8].upper()
        order = MarketOrder.objects.create(
            buyer=request.user,
            total_price=subtotal,
            shipping_address=shipping_address,
            payment_method=payment_method,
            payment_status="Paid" if payment_method == "Wallet" else "Pending",
            status="Confirmed",
            tracking_id=tracking_id,
        )

        if payment_method == "Wallet":
            wallet.virtual_balance = Decimal(str(wallet.virtual_balance)) - Decimal(
                str(subtotal)
            )
            wallet.save()
            WalletTransaction.objects.create(
                wallet=wallet,
                amount=-Decimal(str(subtotal)),
                transaction_type="Debit",
                description=f"Market Order #{order.pk} payment",
            )

        for item in reloaded_items:
            listing = item["listing"]
            qty = item["quantity"]
            price = item["price"]

            MarketOrderItem.objects.create(
                order=order,
                listing=listing,
                crop_name=listing.crop_name,
                price=price,
                quantity=qty,
            )

            listing.stock -= qty
            if listing.stock <= 0:
                listing.stock = 0
                listing.status = "Sold"
            listing.save()

            if payment_method == "Wallet":
                seller_wallet, _ = Wallet.objects.get_or_create(user=listing.seller)
                seller_wallet.virtual_balance = Decimal(
                    str(seller_wallet.virtual_balance)
                ) + Decimal(str(price * qty))
                seller_wallet.save()
                WalletTransaction.objects.create(
                    wallet=seller_wallet,
                    amount=Decimal(str(price * qty)),
                    transaction_type="Credit",
                    description=f"Sale: {listing.crop_name} (Order #{order.pk})",
                )

            Notification.objects.create(
                user=listing.seller,
                title="Crop Sold!",
                message=f"Your listing '{listing.crop_name}' was purchased (Order #{order.pk}).",
                category="price",
            )

        if not buy_now:
            CartItem.objects.filter(user=request.user).delete()

        Notification.objects.create(
            user=request.user,
            title="Order Placed!",
            message=f"Order #{order.pk} placed successfully for ₹{subtotal}.",
            category="price",
        )
        messages.success(request, f"Order #{order.pk} placed successfully!")
        return redirect("track_order", pk=order.pk)


def _build_default_shipping_address(user):
    try:
        profile = user.farmer_profile
        parts = [p for p in (profile.village, profile.district, profile.state) if p]
        return ", ".join(parts)
    except Exception:
        return ""


@login_required(login_url="/login/")
def marketplace_checkout(request):
    buy_now = request.GET.get("buy_now") == "1" or request.POST.get("buy_now") == "1"
    wallet, _ = Wallet.objects.get_or_create(user=request.user)

    items_summary, subtotal, listing_id, qty, error_redirect = _build_checkout_items(
        request, buy_now
    )
    if error_redirect:
        return error_redirect

    if request.method == "POST":
        shipping_address = request.POST.get("shipping_address", "").strip()
        payment_method = request.POST.get("payment_method", "Wallet").strip()

        if not shipping_address:
            messages.error(request, "Please provide a shipping address.")
        elif payment_method not in ["Wallet", "COD"]:
            messages.error(request, "Invalid payment method selected.")
        else:
            order_redirect = _process_checkout_order(
                request,
                wallet,
                items_summary,
                subtotal,
                buy_now,
                shipping_address,
                payment_method,
            )
            if order_redirect:
                return order_redirect

    return render(
        request,
        "marketplace_checkout.html",
        {
            "items_summary": items_summary,
            "subtotal": subtotal,
            "total": subtotal,
            "wallet": wallet,
            "default_address": _build_default_shipping_address(request.user),
            "buy_now": buy_now,
            "listing_id": listing_id if buy_now else None,
            "quantity": qty if buy_now else None,
            "NAV_ACTIVE": "marketplace",
        },
    )


# MARKETPLACE MY LISTINGS & MY ORDERS


@login_required(login_url="/login/")
def marketplace_my_listings(request):
    from django.db.models import Avg, Sum

    listings = MarketListing.objects.filter(seller=request.user).order_by("-created_at")

    total_listings = listings.count()
    active_listings = listings.filter(status="Available", stock__gt=0).count()

    # Products sold (sum of quantity in Shipped/Delivered/Confirmed orders)
    from .models import MarketOrderItem

    sold_aggregation = MarketOrderItem.objects.filter(
        listing__seller=request.user,
        order__status__in=["Confirmed", "Shipped", "Delivered"],
    ).aggregate(total_sold=Sum("quantity"), total_rev=Sum("price"))

    products_sold = sold_aggregation["total_sold"] or 0
    total_revenue = sold_aggregation["total_rev"] or 0.0

    # Total orders received
    total_orders = (
        MarketOrderItem.objects.filter(listing__seller=request.user)
        .values("order")
        .distinct()
        .count()
    )

    # Average rating
    avg_rating_val = MarketReview.objects.filter(
        listing__seller=request.user
    ).aggregate(Avg("rating"))["rating__avg"]
    avg_rating = (
        round(float(avg_rating_val), 1) if avg_rating_val is not None else "No ratings"
    )

    return render(
        request,
        "marketplace_my_listings.html",
        {
            "listings": listings,
            "total_listings": total_listings,
            "active_listings": active_listings,
            "products_sold": products_sold,
            "total_orders": total_orders,
            "total_revenue": total_revenue,
            "avg_rating": avg_rating,
            "NAV_ACTIVE": "marketplace",
        },
    )


@login_required(login_url="/login/")
def marketplace_my_orders(request):
    orders = (
        MarketOrder.objects.filter(buyer=request.user)
        .prefetch_related("items__listing")
        .order_by("-created_at")
    )
    return render(
        request,
        "marketplace_my_orders.html",
        {"orders": orders, "NAV_ACTIVE": "marketplace"},
    )


@login_required(login_url="/login/")
def track_order(request, pk):
    order = get_object_or_404(MarketOrder, pk=pk, buyer=request.user)
    status_steps = ["Pending", "Confirmed", "Shipped", "Delivered"]
    current_step = (
        status_steps.index(order.status) if order.status in status_steps else 0
    )
    return render(
        request,
        "track_order.html",
        {
            "order": order,
            "status_steps": status_steps,
            "current_step": current_step,
            "NAV_ACTIVE": "marketplace",
        },
    )


# ENTERPRISE ADMIN DASHBOARD & INSURANCE PLAN MANAGEMENT

from .forms import InsurancePlanForm


@login_required(login_url="/login/")
def enterprise_admin_dashboard(request):
    if not request.user.is_staff:
        messages.error(request, "Access denied. Staff only.")
        return redirect("dashboard")

    from .models import (
        Consultation,
        InsuranceApplication,
        InsuranceClaim,
        LoanApplication,
    )

    loan_applications = LoanApplication.objects.select_related("user", "plan").order_by(
        "-applied_on"
    )
    insurance_applications = InsuranceApplication.objects.select_related(
        "user", "plan"
    ).order_by("-applied_on")
    damage_claims = InsuranceClaim.objects.select_related("farmer").order_by(
        "-created_at"
    )
    consultations = Consultation.objects.select_related("farmer", "expert").order_by(
        "-created_at"
    )
    insurance_plans = InsurancePlan.objects.all().order_by("category", "name")
    insurance_plan_form = InsurancePlanForm()

    return render(
        request,
        "enterprise_admin.html",
        {
            "loan_applications": loan_applications,
            "insurance_applications": insurance_applications,
            "damage_claims": damage_claims,
            "consultations": consultations,
            "insurance_plans": insurance_plans,
            "insurance_plan_form": insurance_plan_form,
            "NAV_ACTIVE": "admin",
        },
    )


@login_required(login_url="/login/")
def admin_update_loan_status(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    from .models import LoanApplication

    app = get_object_or_404(LoanApplication, pk=pk)
    new_status = request.POST.get("status")
    if new_status in ["Pending", "Approved", "Rejected", "Disbursed"]:
        app.status = new_status
        app.save()
        Notification.objects.create(
            user=app.user,
            title="Loan Application Update",
            message=f"Your loan application for '{app.plan.name}' has been {new_status}.",
            category="finance",
        )
        messages.success(request, f"Loan application status updated to {new_status}.")
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def admin_update_insurance_status(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    app = get_object_or_404(InsuranceApplication, pk=pk)
    new_status = request.POST.get("status")
    if new_status in ["Pending", "Approved", "Rejected"]:
        app.status = new_status
        app.save()
        Notification.objects.create(
            user=app.user,
            title="Insurance Application Update",
            message=f"Your insurance application for '{app.plan.name}' has been {new_status}.",
            category="finance",
        )
        messages.success(
            request, f"Insurance application status updated to {new_status}."
        )
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def admin_update_claim_status(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    from .models import InsuranceClaim

    claim = get_object_or_404(InsuranceClaim, pk=pk)
    new_status = request.POST.get("status")
    if new_status in ["Pending", "Under Review", "Approved", "Rejected"]:
        claim.status = new_status
        claim.save()
        Notification.objects.create(
            user=claim.farmer,
            title="Damage Claim Update",
            message=f"Your damage claim has been updated to: {new_status}.",
            category="finance",
        )
        messages.success(request, f"Claim status updated to {new_status}.")
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def admin_create_insurance_plan(request):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    if request.method == "POST":
        form = InsurancePlanForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Insurance plan created successfully.")
        else:
            messages.error(request, "Failed to create plan. Please check the form.")
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def admin_edit_insurance_plan(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    plan = get_object_or_404(InsurancePlan, pk=pk)
    if request.method == "POST":
        form = InsurancePlanForm(request.POST, instance=plan)
        if form.is_valid():
            form.save()
            messages.success(request, f"Plan '{plan.name}' updated successfully.")
        else:
            messages.error(request, "Failed to update plan. Please check the form.")
    return redirect("enterprise_admin_dashboard")


@login_required(login_url="/login/")
def admin_delete_insurance_plan(request, pk):
    if not request.user.is_staff:
        messages.error(request, "Access denied.")
        return redirect("dashboard")
    plan = get_object_or_404(InsurancePlan, pk=pk)
    plan_name = plan.name
    plan.delete()
    messages.success(request, f"Plan '{plan_name}' deleted successfully.")
    return redirect("enterprise_admin_dashboard")


@require_POST
def create_razorpay_order_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Please login to upgrade."}, status=401)

    import time

    import requests

    amount = 19900  # ₹199 = 19900 paise
    currency = "INR"

    url = "https://api.razorpay.com/v1/orders"
    payload = {
        "amount": amount,
        "currency": currency,
        "receipt": f"receipt_user_{request.user.id}_{int(time.time())}",
    }

    key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
    key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")

    if not key_id or not key_secret:
        return JsonResponse({"error": "Razorpay keys are not configured."}, status=500)

    try:
        response = requests.post(
            url, json=payload, auth=(key_id, key_secret), timeout=10
        )
        if response.status_code == 200 or response.status_code == 201:
            order_data = response.json()
            return JsonResponse(
                {
                    "order_id": order_data["id"],
                    "amount": amount,
                    "currency": currency,
                    "key_id": key_id,
                }
            )
        else:
            return JsonResponse(
                {"error": f"Failed to create order with Razorpay: {response.text}"},
                status=response.status_code,
            )
    except requests.RequestException as e:
        logger.warning("Razorpay order request failed: %s", e)
        return JsonResponse({"error": str(e)}, status=500)
    except Exception as e:
        logger.error("Unexpected error creating Razorpay order: %s", e)
        return JsonResponse({"error": str(e)}, status=500)


@require_POST
def verify_razorpay_payment_api(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Please login to verify payment."}, status=401)

    import hashlib
    import hmac

    try:
        data = json.loads(request.body)
        razorpay_order_id = data.get("razorpay_order_id")
        razorpay_payment_id = data.get("razorpay_payment_id")
        razorpay_signature = data.get("razorpay_signature")

        if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
            return JsonResponse(
                {"error": "Missing payment verification details."}, status=400
            )

        key_secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")
        if not key_secret:
            return JsonResponse(
                {"error": "Razorpay key secret is not configured."}, status=500
            )

        msg = f"{razorpay_order_id}|{razorpay_payment_id}"
        generated_signature = hmac.new(
            key_secret.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        if hmac.compare_digest(generated_signature, razorpay_signature):
            request.session["is_pro"] = True
            request.session["user_plan"] = "Smart Farmer Pro"

            messages.success(
                request,
                "Congratulations! You have successfully upgraded to Smart Farmer Pro.",
            )

            return JsonResponse(
                {"success": True, "message": "Payment verified successfully."}
            )
        else:
            return JsonResponse(
                {"error": "Payment verification failed: invalid signature."}, status=400
            )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)
