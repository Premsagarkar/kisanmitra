from django.contrib.auth.models import User
from django.test import TestCase

from .models import FavoriteScheme, GovernmentScheme, YieldPredictionHistory
from .services.language_detector import detect_language
from .services.scheme_matcher import calculate_eligibility_scores
from .services.yield_prediction import calculate_yield_and_profit


class AgroSathiServicesTestCase(TestCase):

    def test_language_detection(self):
        """Test Unicode script language detection."""
        # Kannada
        kn_res = detect_language("ನಮಸ್ಕಾರ")
        self.assertEqual(kn_res["code"], "kn")
        self.assertEqual(kn_res["language"], "Kannada")

        # Telugu
        te_res = detect_language("నమస్కారం")
        self.assertEqual(te_res["code"], "te")
        self.assertEqual(te_res["language"], "Telugu")

        # English
        en_res = detect_language("How to irrigate rice fields?")
        self.assertEqual(en_res["code"], "en")
        self.assertEqual(en_res["language"], "English")

    def test_yield_and_profit_prediction(self):
        """Test yield calculation multipliers and output calculations."""
        inputs = {
            "crop_type": "Wheat",
            "farm_size": 2.0,
            "soil_type": "loamy",
            "season": "winter",
            "rainfall": 400.0,
            "temperature": 22.0,
            "seed_cost": 2000,
            "fertilizer_cost": 3000,
            "labor_cost": 4000,
        }
        outputs = calculate_yield_and_profit(inputs)

        # Total cost check: 2000 + 3000 + 4000 = 9000
        self.assertEqual(outputs["estimated_expenses"], 9000.0)
        # Expected yield must be positive
        self.assertGreater(outputs["expected_yield"], 0)
        # Estimated revenue must be positive
        self.assertGreater(outputs["estimated_revenue"], 0)

    def test_scheme_matching_eligibility(self):
        """Test scheme eligibility matcher rules."""
        # Setup dummy GovernmentScheme
        s = GovernmentScheme.objects.create(
            scheme_id="test-pmksy",
            title="Pradhan Mantri Krishi Sinchayee Yojana (PMKSY) - Test",
            short_description="Irrigation support",
            description="Irrigation support test scheme",
            category="irrigation",
            states=["Maharashtra", "Rajasthan"],
            eligibility="Dryland/Rainfed and small farmers",
            benefits="Subsidy on micro-irrigation systems",
            apply_url="https://pmksy.gov.in",
        )

        inputs = {
            "state": "Maharashtra",
            "category": "small_marginal",
            "land_holding_size": 2.5,
            "crop_type": "Wheat",
            "irrigation_availability": "no",
        }

        results = calculate_eligibility_scores(inputs)
        matched = [r for r in results if r["scheme_id"] == "test-pmksy"]

        # Verify scheme is matched and score is high (due to state, category, and lack of irrigation)
        self.assertEqual(len(matched), 1)
        self.assertGreaterEqual(matched[0]["eligibility_score"], 80)

    def test_disease_detection_image_validation(self):
        """Test leaf validation heuristics on synthetic images."""
        import io

        from PIL import Image

        from .services.disease import _check_leaf_with_cv

        # 1. Create a synthetic green/brown "leaf-like" image (should pass CV check)
        img_green = Image.new("RGB", (128, 128), color=(34, 139, 34))  # Forest Green
        buf_green = io.BytesIO()
        img_green.save(buf_green, format="JPEG")
        green_bytes = buf_green.getvalue()

        self.assertTrue(_check_leaf_with_cv(green_bytes))

        # 2. Create a synthetic document/screenshot image (mostly white background - should fail)
        img_white = Image.new("RGB", (128, 128), color=(255, 255, 255))
        buf_white = io.BytesIO()
        img_white.save(buf_white, format="JPEG")
        white_bytes = buf_white.getvalue()

        self.assertFalse(_check_leaf_with_cv(white_bytes))

        # 3. Create a synthetic dark-mode screenshot / dark image (mostly black background - should fail)
        img_black = Image.new("RGB", (128, 128), color=(5, 5, 5))
        buf_black = io.BytesIO()
        img_black.save(buf_black, format="JPEG")
        black_bytes = buf_black.getvalue()

        self.assertFalse(_check_leaf_with_cv(black_bytes))

        # 4. Create a synthetic non-leaf colored image (e.g. blue image - should fail)
        img_blue = Image.new("RGB", (128, 128), color=(20, 40, 200))
        buf_blue = io.BytesIO()
        img_blue.save(buf_blue, format="JPEG")
        blue_bytes = buf_blue.getvalue()

        self.assertFalse(_check_leaf_with_cv(blue_bytes))


class AgroSathiViewsTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="testfarmer", password="password123"
        )
        self.client.login(username="testfarmer", password="password123")
        # Import models inside the test or use them from .models
        from .models import SavedLocation, WeatherAlert

    def test_weather_page_authenticated(self):
        """Test that weather page loads successfully for authenticated user and queries locations/alerts."""
        from django.urls import reverse

        from .models import SavedLocation, WeatherAlert

        # Create a saved location and a weather alert
        loc = SavedLocation.objects.create(
            user=self.user,
            name="Pune",
            latitude=18.5204,
            longitude=73.8567,
            is_favorite=True,
        )
        alert = WeatherAlert.objects.create(
            user=self.user,
            alert_type="Heavy Rain",
            severity="warning",
            location_name="Pune",
        )

        response = self.client.get(reverse("weather_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pune")
        self.assertContains(response, "Heavy Rain")

    def test_add_saved_location(self):
        """Test adding a saved location."""
        from django.urls import reverse

        from .models import SavedLocation

        response = self.client.post(
            reverse("add_saved_location"),
            {
                "name": "Mumbai",
                "latitude": 19.0760,
                "longitude": 72.8777,
                "is_favorite": "on",
            },
        )
        self.assertEqual(response.status_code, 302)  # Should redirect to weather_page
        self.assertTrue(
            SavedLocation.objects.filter(user=self.user, name="Mumbai").exists()
        )

    def test_marketplace_checkout_wallet(self):
        """Test placing an order using digital wallet payment."""
        from django.urls import reverse

        from .models import MarketListing, MarketOrder, Wallet

        seller = User.objects.create_user(username="seller1", password="password123")
        listing = MarketListing.objects.create(
            seller=seller,
            crop_name="Wheat Grain",
            quantity="100 kg",
            price=1500.00,
            stock=10,
            category="Grains",
            status="Available",
        )
        wallet, _ = Wallet.objects.get_or_create(user=self.user)
        wallet.virtual_balance = 5000.00
        wallet.save()

        # Add to cart
        self.client.post(reverse("cart_add", args=[listing.pk]), {"quantity": 2})

        # Submit checkout with Wallet
        response = self.client.post(
            reverse("marketplace_checkout"),
            {
                "shipping_address": "Village Wheat, District Ag, State MH",
                "payment_method": "Wallet",
            },
        )
        self.assertEqual(response.status_code, 302)

        order = MarketOrder.objects.filter(buyer=self.user).first()
        self.assertIsNotNone(order)
        self.assertEqual(order.payment_method, "Wallet")
        self.assertEqual(order.payment_status, "Paid")
        self.assertEqual(order.total_price, 3000.00)
        self.assertTrue(order.tracking_id.startswith("ORD-"))

        # Balance check: 5000 - 3000 = 2000
        wallet.refresh_from_db()
        self.assertEqual(float(wallet.virtual_balance), 2000.00)

    def test_marketplace_checkout_cod(self):
        """Test placing an order using Cash on Delivery (COD)."""
        from django.urls import reverse

        from .models import MarketListing, MarketOrder, Wallet

        seller = User.objects.create_user(username="seller2", password="password123")
        listing = MarketListing.objects.create(
            seller=seller,
            crop_name="Organic Rice",
            quantity="50 kg",
            price=2000.00,
            stock=5,
            category="Grains",
            status="Available",
        )
        wallet, _ = Wallet.objects.get_or_create(user=self.user)
        wallet.virtual_balance = 100.00  # Low wallet balance
        wallet.save()

        # Buy Now via COD
        response = self.client.post(
            reverse("marketplace_checkout"),
            {
                "buy_now": "1",
                "listing_id": listing.pk,
                "quantity": 1,
                "shipping_address": "Farm Road 45, Village Ag, District Center",
                "payment_method": "COD",
            },
        )
        self.assertEqual(response.status_code, 302)

        order = MarketOrder.objects.filter(buyer=self.user).first()
        self.assertIsNotNone(order)
        self.assertEqual(order.payment_method, "COD")
        self.assertEqual(order.payment_status, "Pending")
        self.assertEqual(order.total_price, 2000.00)

        # Wallet balance should remain untouched
        wallet.refresh_from_db()
        self.assertEqual(float(wallet.virtual_balance), 100.00)
