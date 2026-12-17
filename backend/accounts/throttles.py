from config.throttling import SharedCacheRateThrottle


class _AuthIPThrottle(SharedCacheRateThrottle):
    """Throttle auth endpoints by client IP to slow brute-force/abuse.

    Uses DRF's configured ``NUM_PROXIES`` so arbitrary forwarded headers cannot
    trivially shift the counter to another identifier.
    """

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class AuthLoginThrottle(_AuthIPThrottle):
    scope = "auth_login"


class AuthRefreshThrottle(_AuthIPThrottle):
    scope = "auth_refresh"


class AuthLogoutThrottle(_AuthIPThrottle):
    scope = "auth_logout"


class AuthRegisterThrottle(_AuthIPThrottle):
    scope = "auth_register"


class AuthOTPVerifyThrottle(_AuthIPThrottle):
    scope = "auth_otp_verify"


class AuthOTPResendThrottle(_AuthIPThrottle):
    scope = "auth_otp_resend"


class SellerOnboardingThrottle(_AuthIPThrottle):
    """Throttle seller applications separately from customer registration."""

    scope = "seller_onboarding"
