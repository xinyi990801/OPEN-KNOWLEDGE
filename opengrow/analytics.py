"""Anonymous, privacy-light product counters.

We deliberately store no IP address, user agent, account id, query string or
full referrer. A random first-party cookie is HMAC-hashed for approximate
unique-visitor counting only; it cannot be reversed to a person.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from django.conf import settings
from django.db.models import Count
from django.utils import timezone

from .models import AnalyticsEvent


def visitor_hash(request):
    value = getattr(request, "visitor_hash", "")
    if value:
        return value
    seed = request.COOKIES.get("og_vid") or request.session.session_key or ""
    return hashlib.sha256((settings.SECRET_KEY + "|" + seed).encode("utf-8")).hexdigest() if seed else ""


def record(request, kind, *, path="", crop_key=""):
    try:
        AnalyticsEvent.objects.create(
            kind=kind,
            path=(path or getattr(request, "path", ""))[:300],
            crop_key=(crop_key or "")[:80],
            visitor_hash=visitor_hash(request),
        )
    except Exception:
        pass


def summary(days=14):
    since = timezone.now() - timedelta(days=days)
    events = AnalyticsEvent.objects.filter(created_at__gte=since)
    pageviews = events.filter(kind=AnalyticsEvent.Kind.PAGE_VIEW).count()
    visitors = events.exclude(visitor_hash="").values("visitor_hash").distinct().count()
    crop_views = events.filter(kind=AnalyticsEvent.Kind.CROP_VIEW).count()
    map_views = events.filter(kind=AnalyticsEvent.Kind.MAP_VIEW).count()
    registrations = events.filter(kind=AnalyticsEvent.Kind.REGISTRATION).count()
    guest_starts = events.filter(kind=AnalyticsEvent.Kind.GUEST_START).count()
    plans = events.filter(kind=AnalyticsEvent.Kind.PLAN_GENERATED).count()
    feedback = events.filter(kind=AnalyticsEvent.Kind.FEEDBACK).count()
    top_crops = list(events.filter(kind=AnalyticsEvent.Kind.CROP_VIEW).exclude(crop_key="")
                     .values("crop_key").annotate(count=Count("id")).order_by("-count")[:10])
    days_rows = []
    today = timezone.localdate()
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        day_events = AnalyticsEvent.objects.filter(created_at__date=day)
        days_rows.append({
            "day": day,
            "pageviews": day_events.filter(kind=AnalyticsEvent.Kind.PAGE_VIEW).count(),
            "visitors": day_events.exclude(visitor_hash="").values("visitor_hash").distinct().count(),
            "crops": day_events.filter(kind=AnalyticsEvent.Kind.CROP_VIEW).count(),
            "maps": day_events.filter(kind=AnalyticsEvent.Kind.MAP_VIEW).count(),
            "plans": day_events.filter(kind=AnalyticsEvent.Kind.PLAN_GENERATED).count(),
        })
    return {
        "pageviews": pageviews, "visitors": visitors, "crop_views": crop_views,
        "map_views": map_views, "registrations": registrations, "guest_starts": guest_starts,
        "plans": plans, "feedback": feedback, "top_crops": top_crops,
        "days": days_rows,
    }
