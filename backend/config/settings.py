
"""
Django settings for GreenNest.

Local development: SQLite
Production: PostgreSQL on Render
Frontend: React + Vite on Vercel
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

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


_TRUE_ENV_VALUES = {"true", "1", "yes", "on"}
_FALSE_ENV_VALUES = {"false", "0", "no", "off"}


def _env_bool(name: str, default: bool = False) -> bool:
    """Parse a boolean environment variable without echoing its value."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    normalized = raw.strip().lower()
    if normalized in _TRUE_ENV_VALUES:
        return True
    if normalized in _FALSE_ENV_VALUES:
        return False
    raise ImproperlyConfigured(
        f"{name} must be a boolean value (true/false, 1/0, yes/no, on/off)."
    )


def _env_int(name: str, default: int, *, minimum: int = 0) -> int:
    """Parse an integer environment variable without echoing its value."""
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ImproperlyConfigured(f"{name} must be an integer.") from None
    if value < minimum:
        raise ImproperlyConfigured(f"{name} must be at least {minimum}.")
    return value


def _env_seconds(name: str, default: float) -> float:
    """Parse a positive timeout without echoing its value."""
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ImproperlyConfigured(f"{name} must be a positive number.") from None
    if value <= 0:
        raise ImproperlyConfigured(f"{name} must be a positive number.")
    return value


def _validate_redis_url(url: str) -> None:
    """Validate a Redis URL without ever including it in error output."""
    if not url.startswith(("redis://", "rediss://")):
        raise ImproperlyConfigured(
            "REDIS_URL must use the redis:// or rediss:// scheme."
        )
    authority = url.split("://", 1)[1].split("/", 1)[0].rsplit("@", 1)[-1]
    if not authority or ":" not in authority:
        raise ImproperlyConfigured(
            "REDIS_URL must include a host and port (for example a redis:// URL)."
        )
    host, _, port = authority.rpartition(":")
    if not host or not port.isdigit() or not (0 < int(port) <= 65535):
        raise ImproperlyConfigured("REDIS_URL must include a valid host and port.")


_KNOWN_INSECURE_SECRET_VALUES = {
    "secret",
    "secretkey",
    "mysecretkey",
    "changeme",
    "change-me",
    "change_me",
    "password",
    "development",
    "django-insecure",
    "django-insecure-local-development-only-key",
}


def _validate_secret_key(value: str) -> None:
    """Reject predictable keys using only the variable name in errors."""
    normalized = value.strip()
    lowered = normalized.lower()
    insecure = (
        len(normalized) < 50
        or lowered.startswith("django-insecure-")
        or lowered in _KNOWN_INSECURE_SECRET_VALUES
        or len(set(normalized)) < 5
    )
    if insecure:
        raise ImproperlyConfigured(
            "SECRET_KEY is not safe for deployment. Set a unique random value "
            "of at least 50 characters without a known placeholder prefix."
        )


# ============================================================
# SECURITY SETTINGS
# ============================================================

# DEBUG is explicit: no silent True default, and invalid values fail startup.
DEBUG = _env_bool("DEBUG", False)

_ENVIRONMENT_NAME = os.environ.get(
    "DJANGO_ENV", os.environ.get("ENVIRONMENT", "")
).strip().lower()
_PRODUCTION_MODE = (
    _ENVIRONMENT_NAME in {"production", "prod", "live"}
    or bool(os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip())
)

# Normal settings always require an environment-provided key. There is no
# command-line, test-runner, or framework heuristic that can substitute one.
# Automated tests use the dedicated config.test_settings module instead.
SECRET_KEY = (os.environ.get("SECRET_KEY") or "").strip()
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY environment variable is required. Set a unique random "
        "value of at least 50 characters."
    )
_validate_secret_key(SECRET_KEY)

if _PRODUCTION_MODE and DEBUG:
    raise ImproperlyConfigured(
        "DEBUG must be False in production. Remove DEBUG=True from the "
        "production environment and keep DEBUG explicitly set to False."
    )


# ============================================================
# SHARED CACHE (RATE LIMIT COUNTERS)
# ============================================================

# Security-sensitive DRF throttles use Django's default cache. Production must
# use Redis so counters are shared by every worker and instance. A local-only
# in-memory fallback is permitted outside production for developer convenience;
# config.test_settings overrides it with an isolated in-memory cache for tests.
_REDIS_URL = os.environ.get("REDIS_URL", "").strip()

if _REDIS_URL:
    _validate_redis_url(_REDIS_URL)
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": _REDIS_URL,
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "CONNECTION_POOL_KWARGS": {
                    "max_connections": _env_int("REDIS_MAX_CONNECTIONS", 50, minimum=1),
                    "socket_connect_timeout": _env_seconds("REDIS_CONNECT_TIMEOUT", 2.0),
                    "socket_timeout": _env_seconds("REDIS_SOCKET_TIMEOUT", 2.0),
                    "retry_on_timeout": True,
                },
            },
            "KEY_PREFIX": "greennest",
            "TIMEOUT": 300,
        }
    }
else:
    if _PRODUCTION_MODE:
        # Fail closed: never silently fall back to per-process counters for
        # security-sensitive throttling in production.
        raise ImproperlyConfigured(
            "REDIS_URL environment variable is required in production. "
            "In-memory counters are not shared across workers or instances."
        )
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "greennest-local-development",
        }
    }

ALLOWED_HOSTS = _split_csv_env(
    "ALLOWED_HOSTS",
    ["localhost", "127.0.0.1"],
)

RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()

if RENDER_HOST and RENDER_HOST not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_HOST)

if _PRODUCTION_MODE:
    # Production must use explicit hostnames; wildcard hosts are unsafe.
    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured("ALLOWED_HOSTS must be configured in production.")
    if any(host.strip() == "*" for host in ALLOWED_HOSTS):
        raise ImproperlyConfigured("Wildcard ALLOWED_HOSTS ('*') is not allowed in production.")
    if RENDER_HOST and RENDER_HOST not in ALLOWED_HOSTS:
        # Defensive: auto-append above should have handled this.
        raise ImproperlyConfigured("ALLOWED_HOSTS must include the Render hostname in production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# HTTPS redirect: explicit env control. Production requires HTTPS redirect.
# Render terminates TLS and forwards X-Forwarded-Proto (trusted via SECURE_PROXY_SSL_HEADER).
# Forced off in DEBUG to preserve local HTTP development behavior.
_raw_secure_ssl_redirect = os.environ.get("SECURE_SSL_REDIRECT", "False").lower() in ("true", "1", "yes")
SECURE_SSL_REDIRECT = _raw_secure_ssl_redirect and not DEBUG
if _PRODUCTION_MODE and not SECURE_SSL_REDIRECT:
    raise ImproperlyConfigured("SECURE_SSL_REDIRECT must be True in production.")

# HTTP Strict Transport Security (HSTS).
# Enabled only in production (DEBUG=False) with a conservative rollout duration.
# includeSubDomains and preload stay OFF by default until every relevant
# subdomain is verified HTTPS-only (preload is effectively permanent once
# submitted to browser preload lists).
_SECURE_HSTS_SECONDS_DEFAULT = 300 if not DEBUG else 0
SECURE_HSTS_SECONDS = int(
    os.environ.get("SECURE_HSTS_SECONDS", str(_SECURE_HSTS_SECONDS_DEFAULT))
)
if DEBUG:
    # Never emit HSTS over local HTTP development.
    SECURE_HSTS_SECONDS = 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    os.environ.get("SECURE_HSTS_INCLUDE_SUBDOMAINS", "False").lower()
    in ("true", "1", "yes")
) and not DEBUG
SECURE_HSTS_PRELOAD = (
    os.environ.get("SECURE_HSTS_PRELOAD", "False").lower()
    in ("true", "1", "yes")
) and not DEBUG

# CSRF/session secure flags are configured alongside the refresh-cookie settings below.

# Explicit header control keeps local behaviour unchanged while defaulting to
# a hardened production value (DENY). Can be overridden by env only when a
# verified requirement exists.
_xfo_raw = os.environ.get("X_FRAME_OPTIONS", "").strip().upper()
X_FRAME_OPTIONS = _xfo_raw or ("DENY" if _PRODUCTION_MODE else "SAMEORIGIN")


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
    "rest_framework_simplejwt.token_blacklist",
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
    "config.security.ApiContentSecurityPolicyMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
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
    if _PRODUCTION_MODE:
        raise ImproperlyConfigured(
            "DATABASE_URL environment variable is required in production. "
            "SQLite fallback is only allowed for local development."
        )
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

# ============================================================
# CONTENT SECURITY POLICY
# ============================================================
# Django 6.1+ built-in CSP middleware. API responses get a strict default-deny
# CSP (safe to enforce: JSON API does not execute scripts/styles). The static
# frontend CSP is delivered by Vercel headers (frontend/vercel.json) because the
# SPA is separately hosted.
# Frontend rollout: vercel.json ships CSP in Report-Only mode by default; switch
# to enforced header after real-browser verification (see frontend/vercel.json).
from config.csp import build_api_csp  # noqa: E402

# Strict API CSP is safe to enforce; can be disabled only via explicit env.
_API_CSP_ENABLED = os.environ.get("API_CSP_ENABLED", "True").lower() in ("true", "1", "yes")
SECURE_CSP = {}  # applied per-response by config.security.ApiContentSecurityPolicyMiddleware
# Optional report-only mirror for observation (off by default).
_API_CSP_REPORT_ONLY = os.environ.get("API_CSP_REPORT_ONLY", "False").lower() in ("true", "1", "yes")
SECURE_CSP_REPORT_ONLY = build_api_csp() if _API_CSP_REPORT_ONLY else {}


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

# Refresh tokens are transported in an HttpOnly cookie. Cross-site frontend
# deployments (Vercel -> Render) require SameSite=None + Secure. Local HTTP dev
# cannot use Secure cookies, so dev defaults to Lax unless explicitly overridden.
CSRF_COOKIE_HTTPONLY = False  # frontend may read non-HttpOnly CSRF cookie in same-origin dev
CSRF_COOKIE_SAMESITE = os.environ.get("CSRF_COOKIE_SAMESITE", "Lax" if DEBUG else "None")
# Session cookie stays Lax by default; it is not used by the SPA API auth flow.
SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SECURE = _env_bool("CSRF_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", not DEBUG)
if CSRF_COOKIE_SAMESITE == "None" and not CSRF_COOKIE_SECURE:
    if DEBUG:
        CSRF_COOKIE_SAMESITE = "Lax"
    else:
        raise ImproperlyConfigured(
            "CSRF_COOKIE_SECURE must be True when CSRF_COOKIE_SAMESITE is 'None'."
        )

AUTH_REFRESH_COOKIE_NAME = os.environ.get("AUTH_REFRESH_COOKIE_NAME", "greennest_refresh")
AUTH_REFRESH_COOKIE_PATH = os.environ.get("AUTH_REFRESH_COOKIE_PATH", "/api/auth/")
AUTH_REFRESH_COOKIE_SAMESITE = os.environ.get(
    "AUTH_REFRESH_COOKIE_SAMESITE", "Lax" if DEBUG else "None"
)
# Browsers reject SameSite=None cookies without Secure. Default to the secure
# setting, but never emit an invalid insecure SameSite=None cookie.
AUTH_REFRESH_COOKIE_SECURE = _env_bool("AUTH_REFRESH_COOKIE_SECURE", not DEBUG)
if AUTH_REFRESH_COOKIE_SAMESITE == "None" and not AUTH_REFRESH_COOKIE_SECURE:
    if DEBUG:
        AUTH_REFRESH_COOKIE_SAMESITE = "Lax"
    else:
        raise ImproperlyConfigured(
            "AUTH_REFRESH_COOKIE_SECURE must be True when AUTH_REFRESH_COOKIE_SAMESITE is 'None'."
        )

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

CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "").strip()
CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "").strip()

_cloudinary_parts = [
    bool(CLOUDINARY_CLOUD_NAME),
    bool(CLOUDINARY_API_KEY),
    bool(CLOUDINARY_API_SECRET),
]
if any(_cloudinary_parts) and not all(_cloudinary_parts):
    raise ImproperlyConfigured(
        "Cloudinary configuration is incomplete. Set CLOUDINARY_CLOUD_NAME, "
        "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET together, or leave them unset."
    )


# ============================================================
# RAZORPAY CONFIGURATION
# API credentials can be added later
# ============================================================

RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()

_razorpay_parts = [bool(RAZORPAY_KEY_ID), bool(RAZORPAY_KEY_SECRET)]
if any(_razorpay_parts) and not all(_razorpay_parts):
    raise ImproperlyConfigured(
        "Razorpay configuration is incomplete. Set both RAZORPAY_KEY_ID and "
        "RAZORPAY_KEY_SECRET, or leave both unset to disable Razorpay."
    )
# Webhook secret is required only when Razorpay is enabled; partial/isolated
# webhook-secret config is also invalid to avoid ambiguous deployments.
if RAZORPAY_WEBHOOK_SECRET and not all(_razorpay_parts):
    raise ImproperlyConfigured(
        "RAZORPAY_WEBHOOK_SECRET is set but Razorpay API credentials are incomplete. "
        "Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET, or leave Razorpay settings unset."
    )
if _PRODUCTION_MODE and all(_razorpay_parts) and not RAZORPAY_WEBHOOK_SECRET:
    raise ImproperlyConfigured(
        "RAZORPAY_WEBHOOK_SECRET is required in production when Razorpay is enabled."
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
    # Centralised handler keeps DRF's normal client errors intact and returns
    # a generic response for unexpected server errors.
    "EXCEPTION_HANDLER": "config.exceptions.safe_exception_handler",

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

    # 0 ignores forwarded headers entirely and uses REMOTE_ADDR. Behind a
    # trusted proxy that appends the real client IP, set DRF_NUM_PROXIES=1.
    # Arbitrary leftmost X-Forwarded-For values are never trusted.
    "NUM_PROXIES": _env_int("DRF_NUM_PROXIES", 0),

    # Throttling is applied per-view for sensitive endpoints (auth, onboarding,
    # payments). Counters live in the shared cache configured above.
    "DEFAULT_THROTTLE_RATES": {
        "auth_login": os.environ.get("DRF_THROTTLE_AUTH_LOGIN", "10/min"),
        "auth_refresh": os.environ.get("DRF_THROTTLE_AUTH_REFRESH", "60/min"),
        "auth_logout": os.environ.get("DRF_THROTTLE_AUTH_LOGOUT", "10/min"),
        "auth_register": os.environ.get("DRF_THROTTLE_AUTH_REGISTER", "5/hour"),
        "auth_otp_verify": os.environ.get("DRF_THROTTLE_AUTH_OTP_VERIFY", "10/min"),
        "auth_otp_resend": os.environ.get("DRF_THROTTLE_AUTH_OTP_RESEND", "5/hour"),
        "seller_onboarding": os.environ.get(
            "DRF_THROTTLE_SELLER_ONBOARDING", "5/hour"
        ),
        "payment_sensitive": os.environ.get("DRF_THROTTLE_PAYMENT_SENSITIVE", "30/min"),
    },
}


# ============================================================
# JWT AUTHENTICATION
# ============================================================

SIMPLE_JWT = {
    # Short-lived access tokens limit the window in which a stolen bearer
    # token can be used. The frontend refreshes them transparently once.
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=_env_int("JWT_ACCESS_TOKEN_MINUTES", 15, minimum=1)
    ),

    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=_env_int("JWT_REFRESH_TOKEN_DAYS", 7, minimum=1)
    ),

    "AUTH_HEADER_TYPES": ("Bearer",),

    # Each refresh returns a new refresh token and revokes the one used.
    # Logout explicitly blacklists the active refresh token.
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,

    # Refuse tokens for accounts that have been deactivated.
    "CHECK_USER_IS_ACTIVE": True,
}


# ============================================================
# DEFAULT PRIMARY KEY
# ============================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
