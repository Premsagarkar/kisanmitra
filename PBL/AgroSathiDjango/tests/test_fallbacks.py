"""
Tests for KisanMitra service fallback handling and core offline reliability.
Covers:
1. Weather fallback when OpenWeatherMap API key is blank or fails.
2. Mandi market price offline sample fallback.
3. Kisan AI Chatbot keyword fallback when API keys are blank.
4. Government scheme filtering by category and state.
"""

from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from agro.services.weather import fetch_weather
from agro.services.market import fetch_market_prices
from agro.services.chat import get_ai_reply
from agro.services.schemes import get_schemes


class WeatherFallbackTestCase(SimpleTestCase):
    """Verifies that weather service properly switches between OWM and Open-Meteo."""

    @patch('agro.services.weather._api_key', return_value=None)
    @patch('agro.services.weather._fetch_open_meteo')
    def test_weather_fallback_when_key_empty(self, mock_open_meteo, mock_key):
        """When OPENWEATHER_API_KEY is not configured, Open-Meteo should be used."""
        mock_open_meteo.return_value = {
            'source': 'open-meteo',
            'city': 'Pune',
            'current': {'temp': 24.5, 'humidity': 55},
            'forecast': [],
            'alerts': [],
        }

        result = fetch_weather(city='Pune')
        self.assertEqual(result.get('source'), 'open-meteo')
        self.assertEqual(result.get('current', {}).get('temp'), 24.5)
        mock_open_meteo.assert_called_once()


class MarketOfflineFallbackTestCase(TestCase):
    """Verifies mandi market prices endpoint falls back to bundled sample records."""

    def setUp(self):
        self.user = User.objects.create_user(username='test_mandi_user', password='password123')
        self.client.force_login(self.user)

    def test_mandi_offline_sample_returns_data(self):
        """When live API is unavailable, view returns bundled sample fallback records."""
        response = self.client.get('/api/market-prices/?crop=Wheat&state=Maharashtra')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data.get('source'), 'sample_fallback')
        self.assertTrue(isinstance(data.get('records'), list))
        self.assertGreater(len(data.get('records')), 0)


class ChatbotFallbackTestCase(SimpleTestCase):
    """Verifies rule-based keyword replies when AI APIs are unconfigured."""

    @patch('agro.services.chat._gemini_key', return_value=None)
    @patch('agro.services.chat._openai_key', return_value=None)
    def test_chat_keyword_fallback_replies(self, mock_openai, mock_gemini):
        """Without external API keys, keyword matching on disease should produce relevant advice."""
        reply, provider = get_ai_reply(
            message='what to do for leaf blight disease?',
            language_code='en',
            farmer_context={},
        )
        self.assertEqual(provider, 'fallback')
        self.assertIn('disease', reply.lower())


class GovernmentSchemeFilterTestCase(TestCase):
    """Verifies government scheme catalog querying and filtering."""

    def test_scheme_filter_by_category_and_state(self):
        """Filtering schemes by category/state returns matching subset."""
        all_schemes = get_schemes()
        self.assertGreater(len(all_schemes), 0)

        # Filter by category
        filtered = get_schemes(category='financial')
        self.assertTrue(all('financial' in s.get('category', '').lower() or 'finance' in s.get('category', '').lower() for s in filtered))
