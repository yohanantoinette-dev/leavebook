from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import SimpleRateThrottle

from .models import User


class CookieSessionAuthentication(SessionAuthentication):
    """DRF answers 403 when nobody is signed in unless this header is defined.
    With it, 401 means "sign in" and 403 means "signed in, but not allowed"."""

    def authenticate_header(self, request):
        return "Session"


class IsEmployee(IsAuthenticated):
    message = "Only employees can do this."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == User.Role.EMPLOYEE


class IsManager(IsAuthenticated):
    message = "Only managers can do this."

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.role == User.Role.MANAGER


class LoginThrottle(SimpleRateThrottle):
    """Limits password guessing per account. Keyed on the email because every request
    reaches this app from the frontend container, so they share one IP address."""

    scope = "login"

    def get_cache_key(self, request, view):
        data = request.data if isinstance(request.data, dict) else {}
        email = str(data.get("email", "")).strip().lower()[:254]
        return self.cache_format % {"scope": self.scope, "ident": email.encode().hex()}
