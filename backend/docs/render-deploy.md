# Render Backend Deployment (GreenNest) — Manual Setup

This file documents the **manual Render dashboard configuration** for the existing Django backend. No production deployment is performed by code changes.

## Confirmed project facts (from repo)
- Backend service origin (confirmed by project owner): `https://greennest-backend-new.onrender.com`
- Django: 6.1.4 (Django 6.x requires Python >= 3.12). Repo pins runtime in `backend/runtime.txt`.
- WSGI app: `config.wsgi:application` (`backend/config/wsgi.py`), settings `config.settings`.
- DB: PostgreSQL via `DATABASE_URL` (dj-database-url) in production; SQLite only when `DATABASE_URL` is empty (local dev). `DB_SSL_REQUIRE` defaults to True for postgres URLs.
- Static files: WhiteNoise (`whitenoise.middleware.WhiteNoiseMiddleware`) + `CompressedManifestStaticFilesStorage`, `STATIC_ROOT=backend/staticfiles`, `STATIC_URL=/static/`.
- Media uploads: Cloudinary (external) via env credentials; default file storage remains filesystem for local/dev only. Do not move Cloudinary media to local storage.
- Health check: `GET /api/health/` (public). Returns 200 `{"status":"ok","database":"ok"}` when DB `SELECT 1` succeeds; 503 `{"status":"unhealthy","database":"unavailable"}` on DB failure. No secrets/internal details exposed.
- Shared throttling/security: DRF throttles use Django cache; **production requires `REDIS_URL`** (settings raise if missing when production-mode). Redis must be provisioned/shared across instances/workers.

## Render service settings (enter manually)
- **Environment:** Python
- **Root Directory:** `backend`
- **Python version:** pinned by `backend/runtime.txt` (`python-3.13.2`, compatible with Django 6.1.4 and current deps). Keep pinned/reproducible; do not upgrade Django/Python arbitrarily.
- **Build Command:**
  ```bash
  pip install --upgrade pip && pip install -r requirements.txt && python manage.py collectstatic --noinput
  ```
- **Pre-Deploy Command (Render) / release step (preferred for migrations):**
  ```bash
  python manage.py migrate --noinput
  ```
  Run migrations as a pre-deploy/release step (single execution) rather than in every web worker start command.
- **Start Command:**
  ```bash
  gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
  ```
  Notes: binds to Render-provided `$PORT`; no secrets in command; adjust workers/threads only to fit instance size.
- **Health Check Path:** `/api/health/`

## Database / migrations (production-safe)
- Set `DATABASE_URL` to the Render PostgreSQL connection string (secret value; do not commit).
- Keep `DB_SSL_REQUIRE=True` (default for postgres) unless the managed DB requires a different verified setting.
- Migrations are present in all apps (`accounts, addresses, cart, categories, orders, products, reviews, sellers, wishlist`); `makemigrations --check --dry-run` must report no changes before deploy.
- Do **not** run migrations against production from local dev. Do **not** delete/rewrite/squash existing migrations. Do **not** switch production to SQLite.
- Deploy order: build + collectstatic -> migrate (pre-deploy/release) -> start gunicorn.

## Required Render environment variable NAMES (values set manually; never commit)
Core/security:
- `SECRET_KEY` (unique random; required)
- `DEBUG` (`False`)
- `DJANGO_ENV` (`production` recommended)
- `ALLOWED_HOSTS` (must include Render backend host)
- `RENDER_EXTERNAL_HOSTNAME` (Render-provided hostname; settings also uses it for host/CSRF)
- `SECURE_SSL_REDIRECT` (`True`)
- `SECURE_HSTS_SECONDS` (conservative rollout value, e.g. `300` initially)
- `SECURE_HSTS_INCLUDE_SUBDOMAINS` / `SECURE_HSTS_PRELOAD` (only when verified)

Database/cache:
- `DATABASE_URL` (Render PostgreSQL)
- `DB_SSL_REQUIRE` (`True` for managed Postgres where required)
- `REDIS_URL` (**required in production** for shared DRF throttling)
- `REDIS_MAX_CONNECTIONS` / `REDIS_CONNECT_TIMEOUT` / `REDIS_SOCKET_TIMEOUT` (optional tuning)
- `DRF_NUM_PROXIES` (set only when behind trusted proxy appending real client IP)

CORS/CSRF/cookies (cross-origin Vercel frontend -> Render backend):
- `CORS_ALLOWED_ORIGINS` (must include actual deployed frontend origin; do not guess)
- `CSRF_TRUSTED_ORIGINS` (must include actual deployed frontend origin and backend origin as needed)
- `CSRF_COOKIE_SECURE` (`True`)
- `CSRF_COOKIE_SAMESITE` (`None` for cross-site cookie auth; requires Secure)
- `SESSION_COOKIE_SECURE` (`True`)
- `SESSION_COOKIE_SAMESITE` (as required)
- `AUTH_REFRESH_COOKIE_SECURE` (`True`)
- `AUTH_REFRESH_COOKIE_SAMESITE` (`None` for cross-site; requires Secure)
- `AUTH_REFRESH_COOKIE_NAME` / `AUTH_REFRESH_COOKIE_PATH` (optional; defaults are safe)

Email/notifications:
- `BREVO_API_KEY` (preferred) or SMTP vars (`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, etc.)
- `DEFAULT_FROM_EMAIL`, `DEFAULT_FROM_NAME`
- `ORDER_NOTIFICATION_EMAIL` / `ADMIN_NOTIFICATION_EMAIL` (as used)

Media/payments:
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`

Frontend (Vercel project env; not a Render backend secret, but must match):
- `VITE_API_BASE_URL` should be `https://greennest-backend-new.onrender.com` (verify in Vercel dashboard; not readable from this repo)

## Security notes (must preserve)
- Do not weaken JWT refresh-cookie rotation/blacklist, CSRF, CORS, CSP, auth throttling, seller authorization, Razorpay signature verification, or safe exception handling.
- Production startup fails fast when `SECRET_KEY` is missing/unsafe, when DEBUG is enabled in production mode, or when `REDIS_URL` is missing in production.
- `/api/health/` is public but minimal (DB ping only, generic responses).

## Pre-deploy verification checklist (local/CI, no prod access)
- `python manage.py test --settings=config.test_settings`
- `python manage.py check --settings=config.test_settings`
- `python manage.py makemigrations --check --dry-run --settings=config.test_settings`
- `python manage.py collectstatic --noinput` (with safe env)
- production-like `python manage.py check --deploy --settings=config.settings` with safe dummy env + `REDIS_URL`
- confirm Render health check path `/api/health/`
