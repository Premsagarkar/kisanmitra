# 🌾 KisanMitra (AgroSaathi): AI-Powered Smart Farming Assistant

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.x-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg)]()
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)]()

> **KisanMitra** is an enterprise-grade, resilient agricultural intelligence platform designed to empower Indian farmers with data-driven decision-making tools. Built with a dual-layer resilient architecture, KisanMitra provides actionable agronomic insights across weather, mandi market dynamics, crop pathology, soil health, and financial security—even under low or offline connectivity.

---

## 📌 Table of Contents
- [Project Overview](#-project-overview)
- [Key Features](#-key-features)
- [Application Screenshots](#-application-screenshots)
- [System Architecture & Resilience](#-system-architecture--resilience)
- [Tech Stack](#-tech-stack)
- [Directory Structure](#-directory-structure)
- [Getting Started & Installation](#-getting-started--installation)
- [Environment Configuration](#-environment-configuration)
- [Running the Application](#-running-the-application)
- [Security & Best Practices](#-security--best-practices)
- [Roadmap & Contributing](#-roadmap--contributing)
- [License](#-license)

---

## 🌾 Project Overview

Indian farmers face frequent uncertainty due to erratic climatic conditions, opaque market intermediaries, emerging plant diseases, and complex government welfare schemes. **KisanMitra** bridges this information gap by uniting cutting-edge machine learning and generative AI with a fail-safe offline fallback layer.

### Core Value Proposition
- **Fault-Tolerant by Design:** Every external dependency (OpenWeather, Agmarknet, Gemini AI, OpenAI) possesses a deterministic offline or heuristic fallback, ensuring zero service disruption.
- **Farmer-Centric UX:** Modern responsive glassmorphism UI built with Bootstrap 5, high-contrast layouts, multi-language toggles, and integrated text-to-speech.
- **Comprehensive Ecosystem:** Goes beyond basic advisory into marketplace equipment trade, peer community forums, digital wallet payments, and agronomist video consultations.

---

## 🚀 Key Features

### 1. 🌦️ Weather Forecasting & Agro-Advisory
- **Multi-Provider Resilience:** Queries OpenWeatherMap with automatic zero-delay fallback to Open-Meteo.
- **Farm-Specific Guidance:** 5-day agro-meteorological forecasting with precipitation alerts, spray advisories, and sowing windows.

### 2. 📈 Market Mandi Price Tracker
- **Real-Time Gov Data:** Seamless integration with Government of India's Agmarknet (`data.gov.in`) APIs.
- **Search & Filters:** Granular filtering across States, Districts, Commodities, and Mandis with CSV export support.
- **Offline Cache:** Automatically falls back to localized historical averages when government endpoints undergo maintenance.

### 3. 🌿 Plant Disease Diagnosis
- **Computer Vision Pipeline:** Powered by Google Gemini Vision multimodal analysis and local MobileNet / CNN deep learning models.
- **Heuristic Engine:** In absence of network/API access, uses image color-histogram and contour heuristic classifiers to identify chlorosis, blight, and fungal lesions.
- **Treatment Plans:** Delivers organic treatments, chemical controls, and preventive measures.

### 4. 🧪 Soil Analysis & Crop Recommendation
- **Physicochemical Assessment:** Analyzes Nitrogen (N), Phosphorus (P), Potassium (K), pH, and Organic Carbon.
- **Nutrient Balancing:** Generates fertilizer dosage recommendations and suggests optimal seasonal crops based on rainfall and soil characteristics.

### 5. 🤖 Multilingual Kisan AI Chatbot
- **Conversational Intelligence:** Leverages Google Gemini 2.0 with optional OpenAI fallback and keyword-based agronomy rule sets.
- **Native Vernacular Support:** Communicates in English, Hindi (हिंदी), Kannada (ಕನ್ನಡ), Marathi (मराठी), and Telugu (తెలుగు).
- **Voice Synthesis:** Integrated Text-to-Speech (TTS) with audio caching for non-literate farmers.

### 6. 🏛️ Government Welfare Schemes Catalog
- **Central & State Directory:** Filter PM-KISAN, PMFBY, Soil Health Card, and state-level agricultural schemes by eligibility, category, and subsidies.
- **Personalized Bookmarks:** Farmers can save schemes directly to their profiles.

### 7. 🚜 Agri Marketplace & Digital Ecosystem
- **Equipment & Produce Trading:** Buy, rent, and sell farming equipment and harvested crops.
- **Digital Farm Wallet & Payments:** PIN-secured digital wallet with transaction history and Razorpay payment gateway integration.
- **Expert Consultations:** Scheduled video consultations with agricultural scientists and extension officers.

---

## 📸 Application Screenshots

Here are real screenshots captured from the running KisanMitra platform:

### 1. Unified Farmer Dashboard & Landing Page
![Home Dashboard](screenshots/01_home_dashboard.png)
*Modern, accessible landing page presenting quick advisory tiles, live weather overview, and service navigation.*

---

### 2. Live Weather Forecasting & Farm Advisory
![Weather Forecast](screenshots/02_weather_forecast.png)
*Detailed 5-day weather telemetry with temperature, humidity, rainfall probability, and actionable field advisories.*

---

### 3. Mandi Price Explorer (Agmarknet Live Tracker)
![Mandi Market Prices](screenshots/03_mandi_prices.png)
*Real-time commodity market prices with state/district filters, price movement trends, and CSV export capabilities.*

---

### 4. AI Plant Disease Detection
![Plant Disease Detection](screenshots/04_disease_detection.png)
*Crop leaf pathology diagnostics providing immediate identification of symptoms, causes, and curative protocols.*

---

### 5. Soil Health Analysis & Advisory
![Soil Analysis](screenshots/05_soil_analysis.png)
*Nutrient evaluation interface with N-P-K classification, pH balancing, and customized fertilizer calculations.*

---

### 6. Multilingual Kisan AI Assistant
![AI Chatbot](screenshots/06_ai_chatbot.png)
*Interactive generative AI chatbot offering conversational agricultural guidance with text-to-speech output.*

---

## 🏗️ System Architecture & Resilience

```
                                  [ Farmer / User ]
                                         │
                                         ▼
                     ┌──────────────────────────────────────┐
                     │          Django Web Framework        │
                     │  (Session Auth, CSRF, Bootstrap 5)   │
                     └──────────────────┬───────────────────┘
                                        │
           ┌────────────────────────────┼────────────────────────────┐
           ▼                            ▼                            ▼
┌────────────────────┐       ┌────────────────────┐       ┌────────────────────┐
│   Weather Engine   │       │    Mandi Engine    │       │    AI / ML Core    │
├────────────────────┤       ├────────────────────┤       ├────────────────────┤
│ 1. OpenWeatherMap  │       │ 1. Agmarknet API   │       │ 1. Gemini 2.0 /    │
│ 2. Open-Meteo      │       │ 2. Cached JSON     │       │    Gemini Vision   │
│ 3. Sample Clima    │       │ 3. Offline Samples │       │ 2. OpenAI Fallback │
│                    │       │                    │       │ 3. Heuristic Rules │
└────────────────────┘       └────────────────────┘       └────────────────────┘
```

---

## 💻 Tech Stack

| Domain | Technologies |
|---|---|
| **Backend Framework** | Python 3.10–3.14, Django 5.x |
| **Frontend & UI** | HTML5, Modern CSS3 (Glassmorphism), JavaScript (ES6+), Bootstrap 5 |
| **Database** | SQLite (Default for quick setup), PostgreSQL-ready |
| **AI & Multimodal Vision** | Google Gemini API (gemini-2.0-flash), OpenAI GPT-4o-mini, Pillow |
| **External APIs** | OpenWeatherMap API, Open-Meteo, data.gov.in Agmarknet API, Razorpay |
| **Audio & Speech** | gTTS (Google Text-to-Speech), Audio caching subsystem |
| **Tools & Versioning** | Git, Git LFS (ML models), PowerShell / Bash deployment helpers |

---

## 📁 Directory Structure

```text
kisanmitra/
│
├── screenshots/                     # Real application screenshots for GitHub
│   ├── 01_home_dashboard.png
│   ├── 02_weather_forecast.png
│   ├── 03_mandi_prices.png
│   ├── 04_disease_detection.png
│   ├── 05_soil_analysis.png
│   └── 06_ai_chatbot.png
│
├── PBL/
│   ├── AgroSathiDjango/             # Primary Enterprise Django Project
│   │   ├── manage.py                # Django CLI management script
│   │   ├── requirements.txt         # Production dependencies
│   │   ├── .env.example             # Clean environment template
│   │   ├── start.bat                # One-click Windows development runner
│   │   │
│   │   ├── AgroSathiDjango/         # Project Settings & Root URL routing
│   │   │   ├── settings.py
│   │   │   ├── urls.py
│   │   │   └── wsgi.py
│   │   │
│   │   ├── agro/                    # Core Agricultural App
│   │   │   ├── models.py            # Farms, Wallet, Loans, Orders, Schemes
│   │   │   ├── views.py             # Business logic & dashboard controllers
│   │   │   ├── forms.py             # Validation and ModelForms
│   │   │   ├── backends.py          # Custom authentication backends
│   │   │   ├── services/            # Decoupled resilient service layer
│   │   │   │   ├── weather.py       # Weather API + fallback
│   │   │   │   ├── market.py        # Mandi price engine
│   │   │   │   ├── chat.py          # Gemini/OpenAI chatbot
│   │   │   │   ├── disease.py       # Crop disease vision service
│   │   │   │   └── schemes.py       # Government schemes finder
│   │   │   ├── templates/           # Glassmorphism HTML templates
│   │   │   └── staticfiles/         # Asset styles, icons, and client scripts
│   │   │
│   │   └── scripts/                 # Maintenance, smoke tests & verification
│   │
│   └── AgroSathi-main/              # Lightweight standalone microservice version
│
├── .gitignore                       # Production Git exclusion configuration
├── .gitattributes                   # Git LFS & line ending normalizer
├── git_push.bat                     # Windows automated Git deployment utility
├── git_push.sh                      # Unix/Linux automated Git deployment utility
└── README.md                        # Master repository documentation
```

---

## 🛠️ Getting Started & Installation

### Prerequisites
- **Python 3.10+** (Tested on Python 3.10, 3.11, 3.12, 3.13, 3.14)
- **Git**
- Optional: Virtual environment manager (`venv`)

### 1. Clone the Repository
```bash
git clone https://github.com/Premsagarkar/kisanmitra.git
cd kisanmitra
```

### 2. Set Up Virtual Environment
```bash
# Navigate to Django project folder
cd PBL/AgroSathiDjango

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Windows (CMD):
.\venv\Scripts\activate.bat
# Linux / macOS:
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## ⚙️ Environment Configuration

1. In `PBL/AgroSathiDjango/`, duplicate the `.env.example` file and rename it to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill in your configuration keys (all external keys are optional; the app works out-of-the-box with local fallbacks):

```ini
# Django Settings
SECRET_KEY=generate-a-strong-random-key-for-production
DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# Weather (Optional: defaults to free Open-Meteo if left blank)
OPENWEATHER_API_KEY=your_openweather_key_here

# Mandi Prices (Optional: defaults to sample cache if left blank)
AGMARKNET_API_KEY=your_data_gov_in_api_key_here

# Kisan AI Chatbot & Disease Vision (Optional: defaults to local rules if blank)
GEMINI_API_KEY=your_google_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash

# Payment Gateway (Optional)
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
```

---

## 🚀 Running the Application

### Option A: Using the One-Click Script (Windows)
Double-click `start.bat` located inside `PBL/AgroSathiDjango/`, or run:
```cmd
start.bat
```
This utility automatically configures your environment, creates database tables, and launches the development server.

### Option B: Standard Django CLI Commands
```bash
# 1. Apply database migrations
python manage.py migrate

# 2. (Optional) Seed agricultural experts & sample schemes
python manage.py seed_experts
python manage.py load_schemes

# 3. Start the development server
python manage.py runserver 8000
```

Open your browser and navigate to:
👉 **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)**

---

## 🔒 Security & Best Practices

- **Zero Hardcoded Credentials:** All private API keys, Razorpay credentials, and Django secret keys are strictly loaded from environment variables via `python-dotenv`.
- **Pre-configured `.gitignore`:** Configured to exclude `.env`, `.venv`, `db.sqlite3`, cached bytecode, and user uploads.
- **Defensive API Wrappers:** External API requests are bounded with explicit connection timeouts and fallback exception handlers.

---

## 🤝 Contributing

Contributions are welcomed! If you wish to improve KisanMitra:
1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.

---

<p align="center">
  Developed with ❤️ for the empowering of Indian Agriculture.
</p>
