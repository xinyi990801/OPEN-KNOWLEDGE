"""Public-beta middleware: anonymous visitor id + privacy-light page counters."""
from __future__ import annotations

import hashlib
import uuid

from django.conf import settings

from .analytics import record
from .models import AnalyticsEvent

COOKIE_NAME = "og_vid"
SKIP_PREFIXES = ("/static/", "/admin/", "/favicon", "/media/", "/ops/", "/__")


class VisitorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        raw = request.COOKIES.get(COOKIE_NAME, "")
        new_cookie = False
        if not raw or len(raw) < 20:
            raw = uuid.uuid4().hex
            new_cookie = True
        request.visitor_hash = hashlib.sha256(
            (settings.SECRET_KEY + "|" + raw).encode("utf-8")
        ).hexdigest()
        response = self.get_response(request)
        if new_cookie:
            response.set_cookie(
                COOKIE_NAME, raw, max_age=60 * 60 * 24 * 365,
                httponly=True, samesite="Lax", secure=not settings.DEBUG,
            )
        return response


class AnalyticsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            if (request.method == "GET" and response.status_code == 200
                    and response.get("Content-Type", "").startswith("text/html")
                    and not request.path.startswith(SKIP_PREFIXES)):
                record(request, AnalyticsEvent.Kind.PAGE_VIEW)
        except Exception:
            pass
        return response
