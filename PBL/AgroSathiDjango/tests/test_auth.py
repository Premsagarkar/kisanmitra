from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from agro.models import FarmerProfile

User = get_user_model()
THIRTY_DAYS_SECONDS = 60 * 60 * 24 * 30


class AuthSessionPersistenceTests(TestCase):
    """Verify registration auto-login, mobile login, and 30-day DB sessions."""

    def _register_payload(self, **overrides):
        data = {
            "username": "farmer@example.com",
            "first_name": "Ramesh Kumar",
            "phone": "9876543210",
            "email": "farmer@example.com",
            "preferred_language": "en",
            "password1": "KisanTest#2026",
            "password2": "KisanTest#2026",
        }
        data.update(overrides)
        return data

    def test_register_auto_logs_in_and_redirects_to_dashboard(self):
        client = Client()
        resp = client.post(reverse("register"), self._register_payload())
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse("dashboard"))

        user = User.objects.get(email="farmer@example.com")
        self.assertNotEqual(user.password, "KisanTest#2026")
        self.assertTrue(user.check_password("KisanTest#2026"))
        self.assertEqual(user.farmer_profile.phone, "9876543210")

        dash_resp = client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)

    def test_login_with_mobile_number_sets_30_day_cookie(self):
        client = Client()
        client.post(reverse("register"), self._register_payload())
        client.get(reverse("logout"))

        # Confirm logged out before re-login
        self.assertEqual(client.get(reverse("dashboard")).status_code, 302)

        resp = client.post(
            reverse("login"),
            {"username": "9876543210", "password": "KisanTest#2026"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse("dashboard"))

        session_cookie = client.cookies.get("sessionid")
        self.assertIsNotNone(session_cookie)
        max_age = int(session_cookie["max-age"])
        self.assertGreaterEqual(max_age, THIRTY_DAYS_SECONDS - 60)
        self.assertLessEqual(max_age, THIRTY_DAYS_SECONDS)

    def test_login_with_wrong_password_fails(self):
        client = Client()
        client.post(reverse("register"), self._register_payload())
        client.get(reverse("logout"))

        resp = client.post(
            reverse("login"),
            {"username": "9876543210", "password": "WrongPassword!99"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Password is incorrect")
        self.assertEqual(client.get(reverse("dashboard")).status_code, 302)

    def test_duplicate_mobile_number_returns_form_error(self):
        client = Client()
        client.post(reverse("register"), self._register_payload())
        client.get(reverse("logout"))

        resp = client.post(
            reverse("register"),
            self._register_payload(
                username="other@example.com",
                email="other@example.com",
                phone="9876543210",
            ),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "An account with this mobile number already exists.")
        self.assertEqual(FarmerProfile.objects.filter(phone="9876543210").count(), 1)

    def test_session_survives_across_new_client_with_same_cookie(self):
        client1 = Client()
        client1.post(reverse("register"), self._register_payload())
        session_id = client1.cookies["sessionid"].value

        # Simulate browser/server restart with a fresh Client reusing sessionid
        client2 = Client()
        client2.cookies["sessionid"] = session_id
        dash_resp = client2.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)

    def test_login_blocks_external_open_redirect(self):
        client = Client()
        client.post(reverse("register"), self._register_payload())
        client.get(reverse("logout"))

        resp = client.post(
            reverse("login") + "?next=https://evil.example.com/phish",
            {"username": "9876543210", "password": "KisanTest#2026"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse("dashboard"))

    def test_homepage_contains_google_site_verification(self):
        client = Client()
        resp = client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(
            resp,
            '<meta name="google-site-verification" content="ZOKJlemTrUYSRhXntwCPR9YBGhtHDa8UR4hiKoY6DNs" />',
        )
