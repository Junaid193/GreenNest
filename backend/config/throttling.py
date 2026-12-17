"""Shared rate-limiting behaviour for GreenNest DRF throttles.

DRF's ``SimpleRateThrottle`` stores counters through ``django.core.cache``.
In production that cache is Redis (see ``config.settings``), so counters are
shared across workers and instances. This module adds one explicit security
policy on top: if the cache backend is unavailable, requests are denied rather
than allowed. Logs contain only exception class names - never cache URLs,
credentials, keys, or exception messages.
"""

import logging

from rest_framework.exceptions import APIException
from rest_framework.throttling import SimpleRateThrottle

logger = logging.getLogger("greennest.throttling")


class ThrottleBackendUnavailable(APIException):
    """Fail-closed response used when the shared throttle cache is down."""

    status_code = 503
    default_detail = "Rate limiting is temporarily unavailable. Please retry shortly."
    default_code = "throttle_backend_unavailable"


class SharedCacheRateThrottle(SimpleRateThrottle):
    """SimpleRateThrottle that fails closed when the shared cache errors."""

    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except ThrottleBackendUnavailable:
            raise
        except Exception as exc:
            # Do not log exc text: Redis exceptions may include URLs,
            # passwords, or counter keys.
            logger.error(
                "Shared throttle backend failure: scope=%s error_type=%s",
                self.scope,
                exc.__class__.__name__,
            )
            raise ThrottleBackendUnavailable() from None
