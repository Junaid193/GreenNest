"""
Content Security Policy configuration for GreenNest.

Policy is intentionally conservative and based on inspected real origins:
- Frontend (Vercel/static): self + Google Fonts + OpenStreetMap tiles + Nominatim reverse geocode + Razorpay checkout.
- Backend API (Django): JSON/API responses use a strict default-deny CSP.
- No unsafe-eval. No broad wildcards. No 'https:' source.

Razorpay SRI note: checkout.js is a mutable provider-hosted script (no stable,
provider-published integrity hash for the exact served bytes). We do not invent
an SRI hash. Compensating controls: exact official https origin, one-time script
injection, CSP allowlist, and mandatory server-side signature verification.
"""
from __future__ import annotations

import os

from django.utils.csp import CSP


def _split_csv_env(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# Known/required origins (keep tight; extend via env only when verified).
RAZORPAY_CHECKOUT_SCRIPT = "https://checkout.razorpay.com"
RAZORPAY_API = "https://api.razorpay.com"
RAZORPAY_FRAME_ORIGINS = [
    "https://api.razorpay.com",
    "https://checkout.razorpay.com",
]
GOOGLE_FONTS_STYLES = "https://fonts.googleapis.com"
GOOGLE_FONTS_STATIC = "https://fonts.gstatic.com"
OSM_TILES = "https://*.tile.openstreetmap.org"
NOMINATIM = "https://nominatim.openstreetmap.org"
CLOUDINARY_MEDIA = "https://res.cloudinary.com"


def _frontend_connect_sources() -> list[str]:
    # Production-safe defaults: no localhost origins. Add verified production API
    # origins explicitly via CSP_CONNECT_SRC_EXTRA (exact origin allowlist only).
    sources = {NOMINATIM, RAZORPAY_API, "https://lumberjack.razorpay.com"}
    for origin in _split_csv_env("CSP_CONNECT_SRC_EXTRA", []):
        sources.add(origin)
    return sorted(sources)


def build_frontend_csp(*, report_only: bool = True) -> dict:
    """CSP for the static React/Vite frontend (delivered via Vercel headers).

    Report-only by default for safe rollout. Move to enforcement after browser
    verification confirms no blocked legitimate resources.
    """
    # Vite production build emits hashed JS/CSS assets (no inline scripts).
    # React/Leaflet use DOM style properties; some libs may set style attributes,
    # so style-src allows 'unsafe-inline' as a constrained trade-off (no scripts).
    policy = {
        "default-src": [CSP.SELF],
        "script-src": [CSP.SELF, RAZORPAY_CHECKOUT_SCRIPT],
        "style-src": [CSP.SELF, CSP.UNSAFE_INLINE, GOOGLE_FONTS_STYLES],
        "img-src": [CSP.SELF, "data:", "blob:", CLOUDINARY_MEDIA, OSM_TILES],
        "font-src": [CSP.SELF, GOOGLE_FONTS_STATIC, "data:"],
        "connect-src": [CSP.SELF, *_frontend_connect_sources()],
        "frame-src": [*RAZORPAY_FRAME_ORIGINS],
        "object-src": [CSP.NONE],
        "base-uri": [CSP.SELF],
        "form-action": [CSP.SELF],
        "frame-ancestors": [CSP.NONE],
        "upgrade-insecure-requests": True,
    }
    return policy


def build_api_csp() -> dict:
    """Strict CSP for JSON API responses (Django).

    Applied only to /api/ responses (see middleware settings usage) so Django
    admin/static HTML pages are not broken by an API-only policy.
    """
    return {
        "default-src": [CSP.NONE],
        "frame-ancestors": [CSP.NONE],
        "base-uri": [CSP.NONE],
        "form-action": [CSP.NONE],
    }


def serialize_csp(policy: dict) -> str:
    """Serialize a Django-CSP-style policy dict to a header value string."""
    parts = []
    for directive, value in policy.items():
        if value is True:
            parts.append(directive)
            continue
        if value is False or value is None:
            continue
        if isinstance(value, (list, tuple, set)):
            items = [str(v) for v in value if v is not None and str(v) != ""]
            if items:
                parts.append(f"{directive} {' '.join(items)}")
        else:
            parts.append(f"{directive} {value}")
    return "; ".join(parts)
