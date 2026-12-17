from config.throttling import SharedCacheRateThrottle


class PaymentSensitiveThrottle(SharedCacheRateThrottle):
    scope = "payment_sensitive"

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = f"user:{request.user.pk}"
        else:
            ident = f"anon:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}
