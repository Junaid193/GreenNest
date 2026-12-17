# Redis-backed shared rate limiting

Security-sensitive DRF throttles use Django's default cache for counters.

## Production configuration

- `REDIS_URL` is required in production and must be a `redis://` or `rediss://`
  URL with an explicit host and port.
- Optional tuning variables:
  - `REDIS_MAX_CONNECTIONS` (integer, minimum 1; default 50)
  - `REDIS_CONNECT_TIMEOUT` (positive seconds; default 2)
  - `REDIS_SOCKET_TIMEOUT` (positive seconds; default 2)
  - `DRF_NUM_PROXIES` (integer, default 0)
  - `DRF_THROTTLE_AUTH_LOGIN`
  - `DRF_THROTTLE_AUTH_REGISTER`
  - `DRF_THROTTLE_AUTH_OTP_VERIFY`
  - `DRF_THROTTLE_AUTH_OTP_RESEND`
  - `DRF_THROTTLE_SELLER_ONBOARDING`
  - `DRF_THROTTLE_PAYMENT_SENSITIVE`

`REDIS_URL` values are never logged or included in validation errors. Production
settings fail at startup when `REDIS_URL` is missing or malformed; they never
silently substitute `LocMemCache`, which would give each process an independent
counter.

## IP identity

DRF's `NUM_PROXIES` defaults to `0`, which ignores `X-Forwarded-For` and uses
`REMOTE_ADDR`. If a trusted reverse proxy appends the real client IP to
`X-Forwarded-For`, set `DRF_NUM_PROXIES=1` to trust only the rightmost address.
Do not set a value larger than the number of trusted proxy hops. Arbitrary
leftmost forwarded values are not trusted with the default configuration.

## Failure policy

Throttle counters must be available for sensitive endpoints. If the shared
cache raises while checking a throttle, `config.throttling.SharedCacheRateThrottle`
returns a generic HTTP 503 response and logs only the exception class and scope.
It does not log cache URLs, credentials, keys, or exception messages, and it
does not allow the request through. This fail-closed policy deliberately makes a
Redis outage degrade availability rather than silently disabling security
throttling.

Local development without `REDIS_URL` and automated tests use isolated in-memory
caches. Those modes are not suitable for multi-worker production throttling.
