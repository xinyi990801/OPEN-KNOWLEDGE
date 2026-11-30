"""Temporary guest mode: skip the login page for demo journeys.

Set OPENGROW_GUEST_MODE=0 to restore normal login requirements. Tests never
auto-login; explicit login/logout/signup paths are never intercepted.
"""
from __future__ import annotations

from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model, login

GUEST_PREFIXES = ("/growing/", "/mine/", "/community/", "/harvest/", "/compost/", "/dao/")


class GuestModeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, "GUEST_MODE", False) and not request.user.is_authenticated:
            if request.path.startswith(GUEST_PREFIXES):
                user_id = request.session.get("guest_user_id")
                user = get_user_model().objects.filter(pk=user_id).first() if user_id else None
                if not user:
                    user = get_user_model().objects.create_user(
                        username=f"guest-{uuid4().hex[:12]}",
                        password=None,
                    )
                    request.session["guest_user_id"] = user.pk
                login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return self.get_response(request)
