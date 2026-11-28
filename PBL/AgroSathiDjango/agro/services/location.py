import logging

from django.contrib.auth.models import User

from agro.models import FarmerProfile, FarmLocation, SavedLocation

from .weather import _geocode_open_meteo, _reverse_geocode_open_meteo

logger = logging.getLogger(__name__)


def get_user_location_context(request):
    """
    Resolves the actual location context for the current user/request.
    Priority:
    1. Active User's FarmLocation (GPS Coordinates + Address)
    2. User's favorite/default SavedLocation (GPS Coordinates + Name)
    3. User's FarmerProfile district and state (Geocoded if needed)
    4. First SavedLocation
    5. Session geolocation (set by client-side browser GPS)
    6. Default fallback (Pune, Maharashtra)

    Returns:
        dict: {
            'latitude': float,
            'longitude': float,
            'city': str,
            'state': str,
            'district': str,
            'source': str
        }
    """
    ctx = {
        "latitude": 18.5204,
        "longitude": 73.8567,
        "city": "",
        "state": "",
        "district": "",
        "source": "no_location",  # Signals the template to show "Set your location"
    }

    # 1. Check Authenticated User FarmLocation
    if request.user.is_authenticated:
        try:
            if hasattr(request.user, "farm_location") and request.user.farm_location:
                farm_loc = request.user.farm_location
                ctx["latitude"] = float(farm_loc.latitude)
                ctx["longitude"] = float(farm_loc.longitude)
                ctx["source"] = "farm_location"

                # Check address parsing
                address = farm_loc.address or ""
                if address:
                    ctx["city"] = address.split(",")[0].strip()
                else:
                    ctx["city"] = "Farm"

                # Try combining with profile details if available
                try:
                    profile = request.user.farmer_profile
                    if profile.district:
                        ctx["district"] = profile.district
                        ctx["city"] = profile.district
                    if profile.state:
                        ctx["state"] = profile.state
                except Exception:
                    pass
                return ctx
        except Exception as e:
            logger.warning(f"Error reading user farm_location: {e}")

        # 2. Check favorite SavedLocation
        try:
            fav_loc = SavedLocation.objects.filter(
                user=request.user, is_favorite=True
            ).first()
            if fav_loc:
                ctx["latitude"] = fav_loc.latitude or ctx["latitude"]
                ctx["longitude"] = fav_loc.longitude or ctx["longitude"]
                ctx["city"] = fav_loc.name
                ctx["district"] = fav_loc.district or fav_loc.name
                ctx["state"] = fav_loc.state or ctx["state"]
                ctx["source"] = "saved_location_favorite"
                return ctx
        except Exception as e:
            logger.warning(f"Error reading favorite SavedLocation: {e}")

        # 3. Check FarmerProfile district and state
        try:
            profile = request.user.farmer_profile
            # Guard: treat literal 'Default' (from old registration form) same as empty
            district = (
                profile.district
                if profile.district not in ("", "Default", "default")
                else ""
            )
            state = (
                profile.state if profile.state not in ("", "Default", "default") else ""
            )
            if district and state:
                ctx["city"] = district
                ctx["district"] = district
                ctx["state"] = state
                ctx["source"] = "profile"
                # Geocode coordinates to ensure they are real
                try:
                    lat, lon, resolved_name = _geocode_open_meteo(
                        f"{district}, {state}"
                    )
                    ctx["latitude"] = lat
                    ctx["longitude"] = lon
                except Exception:
                    pass
                return ctx
        except Exception as e:
            logger.warning(f"Error reading FarmerProfile: {e}")

        # 4. Check any SavedLocation
        try:
            any_loc = SavedLocation.objects.filter(user=request.user).first()
            if any_loc:
                ctx["latitude"] = any_loc.latitude or ctx["latitude"]
                ctx["longitude"] = any_loc.longitude or ctx["longitude"]
                ctx["city"] = any_loc.name
                ctx["district"] = any_loc.district or any_loc.name
                ctx["state"] = any_loc.state or ctx["state"]
                ctx["source"] = "saved_location_first"
                return ctx
        except Exception as e:
            logger.warning(f"Error reading any SavedLocation: {e}")

    # 5. Check Session Geolocation (from browser GPS)
    if "user_lat" in request.session and "user_lon" in request.session:
        try:
            ctx["latitude"] = float(request.session["user_lat"])
            ctx["longitude"] = float(request.session["user_lon"])
            ctx["city"] = request.session.get("user_city", ctx["city"])
            ctx["state"] = request.session.get("user_state", ctx["state"])
            ctx["district"] = request.session.get("user_district", ctx["district"])
            ctx["source"] = "session"
            return ctx
        except Exception as e:
            logger.warning(f"Error reading session coordinates: {e}")

    # 6. Default Fallback
    return ctx
