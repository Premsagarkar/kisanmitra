# KisanMitra (AgroSathi)

A Django web app that helps Indian farmers check weather, track mandi prices,
diagnose crop diseases, analyse soil, and browse government schemes — all in one
place. When an external API is down or the user has no internet, every feature
falls back to cached data or offline heuristics so the page still loads.

Built as a college PBL project. Python 3.14 / Django 5.2.

---

🌐 Live Demo

🚀 Live Website: https://kisanmitra-v09w.onrender.com

Experience KisanMitra live and explore its features.

Deployment: Render
Backend: Django
Hosting: Free Tier
---

## What it does

| Feature | How it works | Fallback when offline |
|---|---|---|
| **Weather** | Calls OpenWeatherMap for a 5-day forecast | Tries Open-Meteo (no key needed), then shows sample climate data |
| **Mandi prices** | Fetches live commodity prices from Agmarknet (`data.gov.in`) | Returns hardcoded sample prices so the UI isn't empty |
| **Disease detection** | Uploads a leaf photo → Gemini Vision analyses it | Falls back to a local TF/CNN model, then a simple colour/contour heuristic |
| **Soil analysis** | Takes N-P-K, pH, organic carbon values and recommends fertiliser + crops | All local logic, no API needed |
| **AI chatbot** | Gemini 2.0 Flash for chat; supports Hindi, Kannada, Marathi, Telugu | OpenAI fallback → keyword rule engine. Voice output via gTTS |
| **Government schemes** | Filter central/state schemes (PM-KISAN, PMFBY, etc.) by category and state | Loaded from DB, works offline |
| **Marketplace** | Buy/sell/rent farming equipment; Razorpay payments; digital wallet | — |

---

## Screenshots

### Home page
![Home Dashboard](screenshots/01_home_dashboard.png)

### Weather forecast
![Weather](screenshots/02_weather_forecast.png)

### Mandi prices
![Mandi Prices](screenshots/03_mandi_prices.png)

### Disease detection
![Disease Detection](screenshots/04_disease_detection.png)

### Soil analysis
![Soil Analysis](screenshots/05_soil_analysis.png)

### AI chatbot
![Chatbot](screenshots/06_ai_chatbot.png)

---

## Architecture

```
                       Farmer (browser)
                             |
                   Django (views + auth)
                             |
        +----------+---------+---------+---------+
        |          |         |         |         |
     Weather    Market    Disease    Chat     Schemes
     service    service   service   service   service
        |          |         |         |         |
  OpenWeather  Agmarknet  Gemini   Gemini    DB query
      ↓            ↓      Vision     ↓
  Open-Meteo   (cached)    ↓      OpenAI
      ↓            ↓     local      ↓
  sample data  sample    model   keyword
               data        ↓     rules
                       heuristic
```

Each service tries its primary API first. If the API key is missing, the network
is down, or the response is an error, it moves to the next fallback automatically.

Interactive HTML diagrams (built with Archify) are in
[`docs/diagrams/`](docs/diagrams/):

### System Architecture
![System Architecture](docs/diagrams/png/architecture.png)
[Open interactive HTML diagram](docs/diagrams/architecture.html)

### Chatbot Sequence
![Chatbot Sequence](docs/diagrams/png/sequence_chat.png)
[Open interactive HTML diagram](docs/diagrams/sequence_chat.html)

### Mandi Data Flow
![Mandi Data Flow](docs/diagrams/png/dataflow_mandi.png)
[Open interactive HTML diagram](docs/diagrams/dataflow_mandi.html)

### Disease Diagnosis Workflow
![Disease Diagnosis Workflow](docs/diagrams/png/workflow_disease.png)
[Open interactive HTML diagram](docs/diagrams/workflow_disease.html)

---

## How the fallbacks work

### Weather (`agro/services/weather.py`)
1. If `OPENWEATHER_API_KEY` is set → call OpenWeatherMap.
2. If that fails or key is blank → call Open-Meteo (free, no key).
3. If that also fails → return sample climate data for the region.

### Mandi prices (`agro/services/market.py`)
1. Call `data.gov.in` Agmarknet API with the user's state/commodity filters.
2. On timeout or error → return pre-built sample price records.

### Chatbot (`agro/services/chat.py`)
1. Send prompt to Gemini 2.0 Flash.
2. If Gemini key is blank or errors → try OpenAI.
3. If both fail → match keywords ("disease", "weather", "irrigation", etc.)
   against a local rule set and return a canned tip.
4. Generate audio with gTTS, cache the MP3.

### Disease detection (`agro/services/disease.py`)
1. Send the uploaded image to Gemini Vision for analysis.
2. If unavailable → run inference on a local MobileNet/CNN model.
3. If no model file → use colour histogram + contour heuristics
   (checks for yellowing/chlorosis, brown spots, etc.).

---

## Tech stack

| Layer | What's used |
|---|---|
| Backend | Python 3.14, Django 5.2, SQLite |
| Frontend | HTML, CSS (glassmorphism), JS, Bootstrap 5 |
| AI / Vision | Google Gemini API, OpenAI (fallback), Pillow, TensorFlow (local model) |
| External APIs | OpenWeatherMap, Open-Meteo, Agmarknet (data.gov.in), Razorpay |
| Audio | gTTS (Google Text-to-Speech) |
| i18n | Django translations — Hindi, Kannada, Marathi, Telugu |

---

## Folder structure

```
kisanmitra/
├── screenshots/                  # app screenshots for the README
├── docs/
│   ├── diagrams/                 # Archify HTML + JSON diagrams
│   └── INTERVIEW_NOTES.md
│
├── PBL/
│   ├── AgroSathiDjango/          # main Django project
│   │   ├── manage.py
│   │   ├── requirements.txt
│   │   ├── .env.example          # env template (copy to .env)
│   │   ├── start.bat             # one-click Windows launcher
│   │   │
│   │   ├── AgroSathiDjango/      # Django settings, urls, wsgi
│   │   │   ├── settings.py
│   │   │   ├── urls.py
│   │   │   └── wsgi.py
│   │   │
│   │   ├── agro/                 # the main app
│   │   │   ├── models.py         # User profile, Farm, Wallet, Loan, Order, Scheme…
│   │   │   ├── views.py          # all view functions
│   │   │   ├── forms.py
│   │   │   ├── backends.py       # custom auth backend
│   │   │   ├── services/         # service layer (one file per feature)
│   │   │   │   ├── weather.py
│   │   │   │   ├── market.py
│   │   │   │   ├── chat.py
│   │   │   │   ├── disease.py
│   │   │   │   └── schemes.py
│   │   │   ├── ml/               # local ML model files
│   │   │   ├── data/             # sample/fallback data files
│   │   │   ├── templates/        # all HTML templates
│   │   │   ├── static/           # CSS, JS, images
│   │   │   └── management/       # custom Django commands
│   │   │       └── commands/
│   │   │           ├── seed_experts.py
│   │   │           ├── load_schemes.py
│   │   │           ├── sync_mandi_prices.py
│   │   │           └── clear_default_locations.py
│   │   │
│   │   ├── tests/                # unit tests
│   │   ├── scripts/              # smoke tests, build helpers
│   │   ├── locale/               # translation files (hi, kn, mr, te)
│   │   └── staticfiles/          # collected static files
│   │
│   └── AgroSathi-main/           # earlier standalone prototype (kept for reference)
│
├── .gitignore
├── .gitattributes
└── README.md
```

---

## Setup

### Prerequisites
- Python 3.12+ (developed on 3.14)
- Git

### 1. Clone and enter the project

```bash
git clone https://github.com/Premsagarkar/kisanmitra.git
cd kisanmitra/PBL/AgroSathiDjango
```

### 2. Create a virtual environment

```bash
python -m venv venv

# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Linux/macOS:
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env and add your API keys (all optional — the app works without them)
```

### 5. Run migrations and start the server

```bash
python manage.py migrate
python manage.py runserver 8000
```

Open **http://127.0.0.1:8000/**

### Optional seed commands

```bash
python manage.py seed_experts      # populate expert profiles
python manage.py load_schemes      # load government schemes into DB
```

---

## Environment variables

All keys are optional. The app works out of the box using free APIs and
offline fallbacks.

| Variable | What it's for |
|---|---|
| `SECRET_KEY` | Django secret key (auto-generated in dev if missing) |
| `DEBUG` | `True` for development |
| `OPENWEATHER_API_KEY` | OpenWeatherMap — if blank, uses Open-Meteo |
| `AGMARKNET_API_KEY` | data.gov.in Agmarknet — if blank, shows sample prices |
| `GEMINI_API_KEY` | Google Gemini (chat + disease vision) — if blank, uses keyword rules |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | Payment gateway — only needed for marketplace payments |

---

## Running tests

```
cd PBL/AgroSathiDjango
python manage.py test
```

Tests cover the main fallback paths:
- Weather falls back when API key is empty
- Mandi returns sample data when offline
- Chatbot uses keyword rules when both AI keys are blank
- Scheme filter works correctly

---

## Known limitations

- **`views.py` is large (~4 000 lines)** — ideally should be split into
  separate view modules per feature, but it works as-is.
- **No production deployment config** — no Gunicorn/Nginx setup, `DEBUG=True`
  by default, `SECRET_KEY` should be rotated for production.
- **SQLite only** — fine for a demo, but would need PostgreSQL for concurrent
  users.
- **Disease model accuracy** — the local CNN model hasn't been benchmarked on a
  proper test set; the heuristic fallback is very basic.
- **No rate limiting** — external API calls don't have per-user throttling.
- **Translations are partial** — some template strings aren't wrapped in
  `{% trans %}` yet.

---

## Future work

- Split `views.py` into feature-based view modules or class-based views.
- Add proper CI with GitHub Actions (lint + test on push).
- Containerise with Docker for easier deployment.
- Replace SQLite with PostgreSQL and add caching (Redis).
- Improve the disease model with a larger training dataset and proper
  evaluation metrics.
- Add WebSocket support for real-time chatbot responses.

---

## What I learned / challenges

1. **API fallback design** — Building a chain of fallbacks (primary API →
   free alternative → local data) for every service was the most interesting
   part. The tricky bit was making sure the fallback logic doesn't mask real
   bugs — I use specific exception types and logging instead of bare
   `except Exception: pass`.

2. **Handling offline mode** — The app needs to be useful even when the
   internet is down. I pre-bundled sample weather data and mandi prices, and
   built a keyword-matching rule engine for the chatbot so it can still answer
   common farming questions without any API.

3. **Multilingual chatbot with voice** — Supporting Hindi, Kannada, Marathi,
   and Telugu meant wiring up Django's i18n framework, passing the language
   to both Gemini and gTTS, and caching generated audio files so we don't
   re-synthesise the same response.

4. **Image upload and analysis** — Handling file uploads securely (checking
   file types, sizes), sending images to Gemini Vision's multimodal API, and
   falling back to a local TensorFlow model taught me a lot about Django's
   file handling and ML model serving.

5. **Razorpay integration** — Implementing the payment flow (create order →
   verify signature → update wallet) with proper error handling was my first
   time working with a payment gateway.

---

## License

MIT — see [LICENSE](LICENSE).
