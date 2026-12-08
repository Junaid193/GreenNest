
"""
Django settings for GreenNest.

Local development: SQLite
Production: PostgreSQL on Render
Frontend: React + Vite on Vercel
"""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url


# ============================================================
# BASE DIRECTORY
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# ============================================================
# LOAD LOCAL ENVIRONMENT VARIABLES
# ============================================================

def _load_dotenv(env_path: Path) -> None:
    """Load local .env variables without overriding system variables."""
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key:
            os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


def _split_csv_env(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ============================================================
# SECURITY SETTINGS
# ============================================================

SECRET_KEY = os.environ.get(
    "SECRET_KEY",
    "django-insecure-local-development-only-key"
)

DEBUG = os.environ.get("DEBUG", "True").lower() in (
    "true", "1", "yes"
)

ALLOWED_HOSTS = _split_csv_env(
    "ALLOWED_HOSTS",
    ["localhost", "127.0.0.1"],
)

RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()

if RENDER_HOST and RENDER_HOST not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_HOST)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = (
    os.environ.get("SECURE_SSL_REDIRECT", "False").lower()
    in ("true", "1", "yes")
)

CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG


# ============================================================
# APPLICATIONS
# ============================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third-party applications
    "rest_framework",
    "corsheaders",

    # GreenNest applications
    "accounts",
    "categories",
    "products",
    "cart",
    "wishlist",
    "addresses",
    "sellers",
    "orders",
    "reviews",
]


# ============================================================
# MIDDLEWARE
# ============================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",

    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# ============================================================
# URL AND WSGI CONFIGURATION
# ============================================================

ROOT_URLCONF = "config.urls"

WSGI_APPLICATION = "config.wsgi.application"


# ============================================================
# TEMPLATES
# ============================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# ============================================================
# DATABASE CONFIGURATION
# Local: SQLite
# Production: PostgreSQL
# ============================================================

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

if DATABASE_URL:
    _is_postgres = DATABASE_URL.startswith(("postgres://", "postgresql://"))
    _ssl_require = os.environ.get(
        "DB_SSL_REQUIRE",
        "True" if _is_postgres else "False",
    ).lower() in ("true", "1", "yes")
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            ssl_require=_ssl_require,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# ============================================================
# PASSWORD VALIDATION
# ============================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# ============================================================
# INTERNATIONALIZATION
# ============================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# ============================================================
# STATIC FILES
# ============================================================

STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage."
            "CompressedManifestStaticFilesStorage"
        ),
    },
}


# ============================================================
# CORS & CSRF CONFIGURATION
# Allow React frontend on Vercel and local dev servers
# ============================================================

_DEFAULT_CORS_ORIGINS = ["https://greennest-frontend.vercel.app"]
if DEBUG:
    _DEFAULT_CORS_ORIGINS += [
        "http://localhost:5173",
        "http://localhost:5174",
    ]

CORS_ALLOWED_ORIGINS = _split_csv_env(
    "CORS_ALLOWED_ORIGINS",
    _DEFAULT_CORS_ORIGINS,
)

if DEBUG:
    for _dev_origin in ("http://localhost:5173", "http://localhost:5174"):
        if _dev_origin not in CORS_ALLOWED_ORIGINS:
            CORS_ALLOWED_ORIGINS.append(_dev_origin)

CORS_ALLOW_CREDENTIALS = True

_DEFAULT_CSRF_ORIGINS = ["https://greennest-frontend.vercel.app"]
if DEBUG:
    _DEFAULT_CSRF_ORIGINS += [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

CSRF_TRUSTED_ORIGINS = _split_csv_env(
    "CSRF_TRUSTED_ORIGINS",
    _DEFAULT_CSRF_ORIGINS,
)

if RENDER_HOST:
    _render_origin = f"https://{RENDER_HOST}"
    if _render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_render_origin)


# ============================================================
# EMAIL CONFIGURATION (BREVO TRANSACTIONAL API + SMTP FALLBACK)
# ============================================================

BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()

BREVO_API_URL = (
    os.environ.get("BREVO_API_URL", "https://api.brevo.com/v3/smtp/email").strip()
    or "https://api.brevo.com/v3/smtp/email"
)

BREVO_TIMEOUT = int(os.environ.get("BREVO_TIMEOUT", 15))

DEFAULT_FROM_NAME = (
    os.environ.get("DEFAULT_FROM_NAME", "GreenNest").strip() or "GreenNest"
)

EMAIL_HOST = os.environ.get(
    "EMAIL_HOST", "smtp.gmail.com"
)

EMAIL_PORT = int(
    os.environ.get("EMAIL_PORT", 587)
)

EMAIL_USE_TLS = os.environ.get(
    "EMAIL_USE_TLS", "True"
).lower() in ("true", "1", "yes")

EMAIL_USE_SSL = os.environ.get(
    "EMAIL_USE_SSL", "False"
).lower() in ("true", "1", "yes")

EMAIL_HOST_USER = os.environ.get(
    "EMAIL_HOST_USER", ""
)

EMAIL_HOST_PASSWORD = os.environ.get(
    "EMAIL_HOST_PASSWORD", ""
)

EMAIL_TIMEOUT = int(
    os.environ.get("EMAIL_TIMEOUT", 15)
)

_ENV_EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "").strip()
if BREVO_API_KEY and _ENV_EMAIL_BACKEND in (
    "",
    "django.core.mail.backends.smtp.EmailBackend",
    "config.email_backends.BrevoEmailBackend",
):
    EMAIL_BACKEND = "config.email_backends.BrevoEmailBackend"
else:
    EMAIL_BACKEND = (
        _ENV_EMAIL_BACKEND or "django.core.mail.backends.smtp.EmailBackend"
    )

DEFAULT_FROM_EMAIL = (
    os.environ.get("DEFAULT_FROM_EMAIL", "").strip()
    or EMAIL_HOST_USER
    or "noreply@greennest.local"
)

ORDER_NOTIFICATION_EMAIL = os.environ.get(
    "ORDER_NOTIFICATION_EMAIL", ""
).strip()

ADMIN_NOTIFICATION_EMAIL = os.environ.get(
    "ADMIN_NOTIFICATION_EMAIL", ""
).strip()


# ============================================================
# CLOUDINARY CONFIGURATION
# ============================================================

CLOUDINARY_CLOUD_NAME = os.environ.get(
    "CLOUDINARY_CLOUD_NAME", ""
)

CLOUDINARY_API_KEY = os.environ.get(
    "CLOUDINARY_API_KEY", ""
)

CLOUDINARY_API_SECRET = os.environ.get(
    "CLOUDINARY_API_SECRET", ""
)


# ============================================================
# RAZORPAY CONFIGURATION
# API credentials can be added later
# ============================================================

RAZORPAY_KEY_ID = os.environ.get(
    "RAZORPAY_KEY_ID", ""
)

RAZORPAY_KEY_SECRET = os.environ.get(
    "RAZORPAY_KEY_SECRET", ""
)

RAZORPAY_WEBHOOK_SECRET = os.environ.get(
    "RAZORPAY_WEBHOOK_SECRET", ""
)


# ============================================================
# EMAIL OTP CONFIGURATION
# ============================================================

OTP_EXPIRY_MINUTES = 5

OTP_MAX_ATTEMPTS = 5

OTP_RESEND_COOLDOWN_SECONDS = 60

OTP_MAX_RESENDS_PER_WINDOW = 5

OTP_RESEND_WINDOW_MINUTES = 60


# ============================================================
# CUSTOM USER MODEL
# ============================================================

AUTH_USER_MODEL = "accounts.User"


# ============================================================
# DJANGO REST FRAMEWORK
# ============================================================

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],

    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],

    "DEFAULT_PAGINATION_CLASS": (
        "rest_framework.pagination.PageNumberPagination"
    ),

    "PAGE_SIZE": 10,
}


# ============================================================
# JWT AUTHENTICATION
# ============================================================

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),

    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),

    "AUTH_HEADER_TYPES": ("Bearer",),
}


# ============================================================
# DEFAULT PRIMARY KEY
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
