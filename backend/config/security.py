"""Security middleware helpers.

Applies the strict API CSP only to /api/ responses so Django admin (HTML) and
non-API routes are not accidentally constrained by an API-only policy.
"""
from __future__ import annotations

from django.conf import settings

from config.csp import build_api_csp, serialize_csp


class ApiContentSecurityPolicyMiddleware:
    header = "Content-Security-Policy"

    def __init__(self, get_response):
        self.get_response = get_response
        self._enabled = bool(getattr(settings, "API_CSP_ENABLED", True))
        policy = build_api_csp() if self._enabled else None
        self._value = serialize_csp(policy) if policy else ""

    def __call__(self, request):
        response = self.get_response(request)
        if not self._enabled or not self._value:
            return response
        path = (request.path or "")
        if path.startswith("/api/") and self.header not in response:
            response[self.header] = self._value
        return response
