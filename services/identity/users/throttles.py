import hashlib

from rest_framework.throttling import SimpleRateThrottle


class LoginPerIP(SimpleRateThrottle):
    """Slows down one machine trying many accounts."""

    scope = "login_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginPerEmail(SimpleRateThrottle):
    """Slows down many machines trying one account."""

    scope = "login_email"

    def get_cache_key(self, request, view):
        email = request.data.get("email") if isinstance(request.data, dict) else None
        if not isinstance(email, str):
            return None
        ident = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": ident}
