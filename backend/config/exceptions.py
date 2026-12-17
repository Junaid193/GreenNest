"""Centralised safe exception handling for GreenNest APIs.

DRF's default handler already converts expected errors (validation,
authentication, permission, not-found, throttling) into safe client responses.
This handler preserves those responses and replaces only unexpected server
errors with a generic message. Unexpected errors are logged using metadata
only - never exception messages, tracebacks, request bodies, headers, or
query strings, which may contain credentials or other sensitive data.
"""

import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger("greennest.api.errors")


def _generic_error_response() -> Response:
    return Response(
        {"detail": "An internal server error occurred."},
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def _describe_context(context) -> tuple[str, str]:
    view = context.get("view")
    request = context.get("request")
    view_name = view.__class__.__name__ if view is not None else "unknown-view"
    method = getattr(request, "method", "UNKNOWN") if request is not None else "UNKNOWN"
    return view_name, method


def safe_exception_handler(exc, context):
    """Return DRF's normal response for known errors, a safe 500 otherwise."""
    response = drf_exception_handler(exc, context)

    if response is not None:
        return response

    view_name, method = _describe_context(context)
    logger.error(
        "Unhandled API exception: view=%s method=%s type=%s",
        view_name,
        method,
        exc.__class__.__name__,
    )
    return _generic_error_response()
