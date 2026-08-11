# KisanMitra: AI-Powered Smart Farming Assistant

## Overview
KisanMitra is a Django-based smart farming platform designed to provide farmers with practical, AI-powered and data-driven decision support.

It combines artificial intelligence, machine learning, live APIs, multilingual support and local fallback systems to provide weather forecasting, mandi price tracking, crop disease analysis, soil guidance, AI chatbot assistance and government scheme discovery.

The platform is designed with resilience in mind so that important functionality can continue working even when external APIs are unavailable.

## Key Highlights
- AI-powered farmer assistance using Google Gemini
- Multi-provider API architecture with automatic fallbacks
- Plant disease detection using image analysis
- Mandi price tracking
- Soil health analysis and crop recommendations
- Multilingual support for Indian farmers
- Offline-resilient architecture for low-connectivity environments
- Django-based modular service architecture

## Features

### Weather Forecasting
- OpenWeatherMap primary provider
- Open-Meteo fallback
- Farmer-friendly weather alerts
- Localized weather guidance

### Market Mandi Price Tracking
- Agmarknet/data.gov.in integration
- Crop, state, district and market search
- Cached/sample fallback
- CSV export

### AI Chatbot
- Google Gemini primary provider
- Optional OpenAI fallback
- Rule-based fallback
- Multilingual conversations

### Plant Disease Detection
- Gemini Vision image analysis
- Optional TensorFlow model
- Local fallback

### Soil Analysis
- NPK analysis
- pH analysis
- Soil type evaluation
- Crop recommendations
- Fertilizer suggestions
- Soil health classification

### Government Schemes
- Scheme discovery
- Search and filtering
- State/category/eligibility filtering
- Favorite schemes

### Voice / TTS
- Text-to-speech
- Audio caching

### Multilingual Support
- Kannada
- Hindi
- Marathi
- Telugu
- English

### Offline Resilience
- API fallback system
- Cached data
- Local rule-based fallback

## Architecture

KisanMitra follows Django MVC architecture with a modular service layer.

- `views.py` handles HTTP requests and returns rendered pages or JSON output.
- Service modules encapsulate business logic and external integrations.
- Database models persist farmer profiles, history, reports, and cache data.

### Request Flow

1. User opens the dashboard or feature page.
2. Django routes the request via `urls.py`.
3. A view in `agro/views.py` processes the request.
4. The view calls the corresponding service module.
5. The service interacts with APIs or fallback logic.
6. Results are returned to the view.
7. The UI renders the final output.
8. AI-enhanced responses are used when available.

### Core Services

- `weather.py` — weather data, geocoding, forecast aggregation, alerts
- `market.py` — mandi pricing, Agmarknet integration, caching, market insights
- `chatbot.py` — prompt generation, provider selection, multilingual responses
- `disease.py` — plant disease prediction using image analysis and fallbacks
- `tts.py` — text-to-speech generation and voice caching

## Project Structure

```
AgroSathiDjango/
├── manage.py
├── README.md
├── requirements.txt
├── requirements-ml.txt
├── AgroSathiDjango/
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── ...
└── agro/
    ├── views.py
    ├── models.py
    ├── urls.py
    ├── services/
    │   ├── weather.py
    │   ├── market.py
    │   ├── chatbot.py
    │   ├── disease.py
    │   ├── tts.py
    │   └── ...
    ├── templates/
    ├── static/
    ├── data/
    └── ml/
```
*(Note: The main Django directory remains named AgroSathiDjango for technical stability)*

## How It Works

1. User opens the platform and navigates to a feature page.
2. Django routes the request through `agro/urls.py`.
3. The matching view in `agro/views.py` receives the request.
4. The view forwards the request to the appropriate service layer.
5. The service attempts to call the configured external API.
6. If the primary API fails, the service uses a secondary API or local fallback.
7. The service returns structured results to the view.
8. The view returns HTML or JSON to the browser.
9. The UI displays weather, mandi prices, chat responses, disease diagnosis, or soil advice.
10. If services are available, answers are enriched with Gemini/OpenAI context.

## API Integrations

- **OpenWeatherMap** — primary weather API
- **Open-Meteo** — fallback weather source with no API key required
- **Agmarknet** — live mandi price data via data.gov.in
- **Google Gemini** — primary chatbot and image analysis service
- **OpenAI** — optional chatbot fallback provider

## Fallback System

This project uses a three-level fallback strategy:

1. **Primary API** — use the main external service when configured.
2. **Secondary API** — switch to a backup service if the primary provider fails.
3. **Local fallback** — use rule-based logic or cached data when external APIs are unavailable.

Examples:
- Weather: `OpenWeatherMap → Open-Meteo`
- Market prices: `Agmarknet → cached sample data`
- Chat: `Gemini → OpenAI → rule-based fallback`
- Disease detection: `Gemini Vision → TensorFlow model → heuristic color analysis`

## Setup Instructions

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/macOS
python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

## Environment Variables

Configure environment variables:

```bash
copy .env.example .env
```

Edit `.env` and add your API keys:

- `GEMINI_API_KEY`
- `AGMARKNET_API_KEY`
- `OPENWEATHER_API_KEY`
- `OPENAI_API_KEY` (optional)

Run migrations and start the server:

```bash
python manage.py migrate
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

## Tech Stack

- Django
- Python
- REST APIs
- Google Gemini / OpenAI
- TensorFlow (optional)
- HTML / CSS / JavaScript

## Future Improvements

- Mobile app support for farmers on the go
- Satellite and remote sensing data integration
- Advanced ML crop yield and pest prediction models
- WhatsApp alerts and notification system

## Contributing

Contributions are welcome. Please open an issue first to discuss what you would like to change.

## License

This project is licensed under the MIT License.
