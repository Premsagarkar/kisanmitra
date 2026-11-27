# Interview Notes — KisanMitra (AgroSathi)

## 60-Second Pitch

KisanMitra is a Django web app I built as a college PBL project to help Indian
farmers make better decisions. It pulls together weather forecasts, live mandi
(market) prices, crop disease detection using AI, soil analysis, and government
scheme information — all in one dashboard.

The part I'm most proud of is the fallback architecture: every feature that
depends on an external API has at least one offline alternative, so the app still
works if the internet is down or an API key isn't set. For example, weather falls
back from OpenWeatherMap to Open-Meteo to sample data; the chatbot goes from
Gemini to OpenAI to a keyword rule engine.

The backend is Django with a service layer that keeps API logic out of views.
The frontend uses Bootstrap 5 with a glassmorphism design. It supports four
Indian languages (Hindi, Kannada, Marathi, Telugu) and has text-to-speech for
farmers who may not read easily.

---

## Architecture (plain words)

```
Browser → Django views (handle auth, routing, templates)
              ↓
         Service layer (one Python module per feature)
              ↓
         External APIs (OpenWeather, Agmarknet, Gemini, OpenAI, Razorpay)
              ↓ (if API fails)
         Fallback: free API → cached/sample data → heuristic rules
```

- **Models:** User profile, Farm, Wallet, Transaction, Loan, Equipment, Order,
  CommunityPost, GovernmentScheme, DiseaseReport, Consultation, etc.
- **Database:** SQLite (single file, no setup needed).
- **Static files:** Served by Django in dev; `collectstatic` for production.
- **Templates:** One base template with blocks; feature pages extend it.

---

## How each fallback chain works

### Weather (`agro/services/weather.py`)
1. `fetch_weather(city)` checks for `OPENWEATHER_API_KEY` in env.
2. If set → calls OpenWeatherMap's 5-day forecast API.
3. If the key is missing or the request fails (timeout, HTTP error) →
   calls Open-Meteo (free, no key required).
4. If Open-Meteo also fails → returns sample climate data from a dict.

### Mandi / Market prices (`agro/services/market.py`)
1. `fetch_market_prices(state, commodity, ...)` calls the `data.gov.in`
   Agmarknet API.
2. On any `requests.RequestException` or empty response → returns sample
   price records (source tagged as `"sample_fallback"`).

### Chat (`agro/services/chat.py`)
1. `get_ai_reply(message, language)` tries Gemini 2.0 Flash first.
2. If `GEMINI_API_KEY` is blank or the call fails → tries OpenAI.
3. If both fail → runs a keyword matcher: looks for words like "disease",
   "weather", "irrigation", "fertilizer" in the message and returns a
   relevant farming tip from a rules dict.
4. After getting a reply, calls gTTS to generate an MP3; caches it by hash
   so repeated messages don't re-generate audio.

### Disease detection (`agro/services/disease.py`)
1. User uploads a leaf photo.
2. The view sends it to `diagnose_disease(image_file)`.
3. First try: Gemini Vision (multimodal) — sends the image bytes to Gemini
   and parses the response.
4. If Gemini is unavailable → loads a local TensorFlow MobileNet/CNN model
   from `agro/ml/` and runs inference.
5. If the model file is missing → uses colour histogram analysis (checks for
   yellow/brown pixel ratios) and contour detection to guess the disease.
6. Returns a dict with disease name, confidence, description, and treatment.

### Schemes (`agro/services/schemes.py`)
1. `get_schemes(category, state)` queries the GovernmentScheme model.
2. Pure DB query — no external API, works fully offline.

---

## 15 Interview Questions & Answers

### Django basics

**1. Why did you choose Django over Flask or FastAPI?**
I needed user auth (login/register/sessions), an admin panel, ORM for
multiple models, form validation, and i18n — Django gives all of that out of
the box. Flask would have meant installing and configuring each one separately.
FastAPI is great for pure APIs but I'm serving server-rendered HTML templates.

**2. How does your URL routing work?**
The project `urls.py` includes `agro/urls.py` with `include()`. All feature
URLs are defined in one file using `path()`. Each URL maps to a view function
in `views.py`. I use named URLs so templates can do `{% url 'weather' %}`.

**3. How do you handle user authentication?**
Django's built-in `auth` framework — `login()`, `logout()`, `@login_required`
decorator. I also have a custom backend in `backends.py` that lets users log
in with their phone number instead of just username. Passwords are hashed by
Django (PBKDF2 by default).

### ORM & Database

**4. Describe your data models.**
Key models: `UserProfile` (extends User with phone, language, location),
`Farm` (name, location, size), `Wallet` (balance, PIN), `Transaction`
(amount, type, timestamp), `Equipment` (for marketplace), `GovernmentScheme`
(name, category, state, eligibility), `DiseaseReport` (image, result, date).
They use standard Django fields — `ForeignKey`, `CharField`, `DecimalField`,
`ImageField`, etc.

**5. Why SQLite and not PostgreSQL?**
For a college project demo, SQLite is simpler — no server to install, the DB
is a single file. If I were deploying for real concurrent users, I'd switch to
PostgreSQL. The Django ORM makes the switch easy since I didn't use any
SQLite-specific SQL.

**6. How do migrations work in your project?**
`makemigrations` detects model changes and creates migration files in
`agro/migrations/`. `migrate` applies them. I didn't modify migrations by
hand. The `start.bat` script runs `migrate` automatically on startup.

### API handling & error handling

**7. Walk me through what happens when a user visits the weather page.**
1. Browser hits `/weather/`. Django calls `weather_view()`.
2. The view gets the city from GET params or the user's saved location.
3. Calls `fetch_weather(city)` from the weather service.
4. The service tries OpenWeatherMap → Open-Meteo → sample data.
5. Returns a dict with temperature, humidity, forecast, etc.
6. The view passes this to the `weather.html` template as context.
7. Template renders a Bootstrap card layout with the forecast data.

**8. How do you handle API timeouts?**
Every `requests.get()` call has an explicit `timeout` parameter (usually
5-10 seconds). If it times out, `requests.Timeout` is caught and the code
moves to the next fallback. I log the error so I can see which APIs are
failing.

**9. Why not just catch all exceptions with `except Exception`?**
Catching `Exception` silently hides bugs — if there's a `TypeError` or
`KeyError` in my parsing logic, I'd never know. I catch specific exceptions
like `requests.RequestException`, `ValueError`, `KeyError` and log them.
If something truly unexpected happens, it bubbles up and I see it in the
Django error page during development.

### Security

**10. How do you manage API keys and secrets?**
All keys are in a `.env` file loaded by `python-dotenv`. `.env` is in
`.gitignore` so it's never committed. The repo includes `.env.example` with
placeholder values. `settings.py` reads them with `os.getenv()`.

**11. What security features does your app have?**
- Django's CSRF protection on all forms.
- `@login_required` on protected views.
- Passwords hashed by Django (PBKDF2).
- File upload validation (type, size checks) before processing images.
- Razorpay signature verification on payment callbacks.
- API keys never hardcoded, loaded from environment.

Things I'd improve: add rate limiting, use HTTPS in production, add
`Content-Security-Policy` headers, and implement proper input sanitisation
on all user inputs.

### Scaling & improvements

**12. What would you change if this had 10,000 users?**
- Switch to PostgreSQL.
- Add Redis for caching (weather data, mandi prices — they don't change
  every second).
- Use Celery for background tasks (syncing mandi prices, sending
  notifications).
- Split `views.py` into separate modules.
- Deploy with Gunicorn + Nginx behind a load balancer.
- Add rate limiting per user on API-dependent endpoints.

**13. How would you add a new feature, say pest alerts?**
Create a new service module `agro/services/pest.py` with a function that
calls a pest data API and has a fallback. Add a view in `views.py`, a URL
in `urls.py`, and a template. If I need to store pest data, add a model
and generate a migration. The service layer pattern makes it clean to add
features without touching existing code.

**14. How would you test this project more thoroughly?**
Right now I have basic unit tests for fallback paths. I'd add:
- Integration tests that spin up the dev server and hit each page.
- Mock-based tests for each service function at every fallback level.
- Form validation tests (invalid inputs, edge cases).
- Selenium/Playwright tests for JS-heavy features like the chatbot.

**15. What's the biggest technical debt in this project?**
`views.py` is about 4,000 lines with all view functions in one file. It
works but it's hard to navigate. I'd refactor it into separate modules:
`views/weather.py`, `views/market.py`, `views/chat.py`, etc., each with
related views, and use an `__init__.py` to re-export them so URLs don't
break.

---

## Weak points and how I'd fix them

| Weak point | How I'd improve it |
|---|---|
| `views.py` is ~4,000 lines | Split into per-feature view modules or convert to class-based views |
| No caching layer | Add Redis caching for weather/mandi data (5-min TTL for weather, 1-hour for prices) |
| SQLite doesn't handle concurrent writes | Switch to PostgreSQL for production |
| Disease model not benchmarked | Collect a proper test set, measure accuracy/precision/recall, retrain if needed |
| No CI/CD | Add GitHub Actions: lint (flake8/ruff), test, check for secrets |
| No rate limiting | Add `django-ratelimit` on API-heavy views |
| Some translations missing | Audit all templates for unwrapped strings, complete `{% trans %}` coverage |
| No logging dashboard | Set up structured logging, send to a service like Sentry in production |
| File uploads not size-limited at server level | Add `DATA_UPLOAD_MAX_MEMORY_SIZE` in settings and Nginx `client_max_body_size` |
| No HTTPS configuration | Add `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` in production settings |
