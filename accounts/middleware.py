"""First-login flow: a user created with a temporary password must choose their own. Admins and the Owner must then add a
second factor (authenticator-app code) before /manage/; everyone else may add one on the Sign-in security page but is never
required to (Will, 2026-11-03). Admins land straight on the authenticator QR page, not a menu (Will, 2026-11-07)."""

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

ALWAYS_ALLOWED = (
    "/accounts/logout/",
    "/accounts/password/change/",
    "/accounts/2fa/",
    "/static/",
    "/django-admin/login/",
)


class FirstLoginMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and not request.path.startswith(ALWAYS_ALLOWED):
            if user.must_change_password:
                return redirect(reverse("account_change_password"))
            if settings.MFA_REQUIRED and user.is_admin and request.path.startswith("/manage/") and not _has_mfa(user):
                return redirect(reverse("mfa_activate_totp"))
        return self.get_response(request)


def _has_mfa(user):
    from allauth.mfa.models import Authenticator

    return Authenticator.objects.filter(user=user).exclude(type=Authenticator.Type.RECOVERY_CODES).exists()
