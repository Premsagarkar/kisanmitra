"""
Custom authentication backend for KisanMitra.

Problem solved
--------------
The registration form sets User.username = email (if provided) or phone number.
The login field is labelled "Mobile Number / Email", so users naturally type their
phone number. Django's default ModelBackend only checks User.username, which means
any user who registered with both an email and a phone can only log in with their
email — the phone number fails silently.

This backend tries the credential against three columns in order:
  1. User.username  (exact, case-sensitive — covers direct-username registrations)
  2. User.email     (case-insensitive — covers email-as-username registrations)
  3. FarmerProfile.phone (stripped — covers phone-number-only registrations)

No existing user data is modified.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

User = get_user_model()


class PhoneEmailBackend(ModelBackend):
    """
    Authenticate against username OR email OR phone number.
    Falls back to the standard ModelBackend password check and
    honours the same `is_active` constraint.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        credential = username.strip()

        # 1. Try username (exact match, case-sensitive — Django default behaviour)
        # 2. Try email (case-insensitive)
        try:
            user = User.objects.get(
                Q(username=credential) |
                Q(email__iexact=credential)
            )
        except User.MultipleObjectsReturned:
            # Edge-case: two accounts share the same email — fall back to username only
            try:
                user = User.objects.get(username=credential)
            except User.DoesNotExist:
                return None
        except User.DoesNotExist:
            # 3. Try FarmerProfile.phone (stripped of whitespace)
            try:
                from .models import FarmerProfile
                profile = FarmerProfile.objects.select_related('user').get(
                    phone=credential
                )
                user = profile.user
            except FarmerProfile.DoesNotExist:
                # Run a dummy password check to prevent timing attacks
                User().set_password(password)
                return None
            except FarmerProfile.MultipleObjectsReturned:
                # Shouldn't happen (phones should be unique), take first active one
                try:
                    from .models import FarmerProfile
                    profile = (
                        FarmerProfile.objects
                        .select_related('user')
                        .filter(phone=credential, user__is_active=True)
                        .first()
                    )
                    if not profile:
                        return None
                    user = profile.user
                except Exception:
                    return None

        # Verify password and is_active (reuses ModelBackend logic)
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
