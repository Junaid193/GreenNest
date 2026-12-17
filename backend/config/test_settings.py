"""Settings used exclusively by the automated test suite.

Normal ``config.settings`` always requires a strong SECRET_KEY from the
environment and contains no test-runner detection heuristics. This module is
the only place where a deterministic test key exists: it supplies that key to
the shared settings for validation, imports all normal settings, then overrides
only test-specific configuration (the key, an in-memory cache, and proxy trust).

Production, staging, WSGI/ASGI servers, management checks and migrations must
never import this module.
"""

import os

# Deterministic, strong-shaped value that satisfies the shared key validation.
# It is deliberately not prefixed with "django-insecure-" so the normal
# validation runs unchanged rather than being bypassed.
TEST_ONLY_SECRET_KEY = "test-only-greennest-secret-key-" + "aB3xY9qZ" * 6

# Normal settings read SECRET_KEY from the environment unconditionally. Seed
# the environment before importing them so validation passes without requiring
# the developer or CI to provide a key explicitly.
os.environ["SECRET_KEY"] = TEST_ONLY_SECRET_KEY

from .settings import *  # noqa: F401,F403,E402  (explicit shared-settings import)

# The deterministic key exists only in this test module, never in production.
SECRET_KEY = TEST_ONLY_SECRET_KEY

# Automated tests must run without a live Redis service. Isolated in-memory
# counters preserve throttle behaviour while keeping tests deterministic.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "greennest-automated-tests",
    }
}

# Ignore forwarded headers in tests; REMOTE_ADDR is the only throttle ident.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "NUM_PROXIES": 0,
}
