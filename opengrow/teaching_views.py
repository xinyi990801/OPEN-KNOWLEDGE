"""Teach any crop, even when it has no local protocol or local window."""
from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render

from .models import BalconyCrop, Crop
from .plan_guides import guide_for


def crop_teaching(request, key):
    crop = get_object_or_404(Crop, pk=key)
    province = (request.GET.get("province") or "").strip()
    city = (request.GET.get("city") or "").strip()
    county = (request.GET.get("county") or "").strip()
    region_code = (request.GET.get("region_code") or "").strip()
    month = request.GET.get("month")
    try:
        month = int(month)
    except (TypeError, ValueError):
        from django.utils import timezone
        month = timezone.localdate().month
    if month not in range(1, 13):
        month = 1
    guide = guide_for(crop)
    from .views import production_index, public_latest, science_sources
    production = production_index().get(crop.pk) or {}
    has_protocol = public_latest().filter(protocol__crop=crop).exists()
    protocols = list(public_latest().filter(protocol__crop=crop)[:3])
    sources = science_sources(crop, has_protocol)
    compost = None
    try:
        from .compost_advice import recommend_setup
        compost = recommend_setup(crop, "planning", "3", "new", "pot")
    except Exception:
        pass
    balcony = BalconyCrop.objects.filter(crop=crop, active=True).prefetch_related("windows").first()
    local_window = []
    local_window_note = ""
    if balcony:
        rows = sorted(balcony.windows.all(), key=lambda w: (w.region != "default", w.region))
        local_window = [{"region": row.region, "months": row.months, "source": row.source,
                         "source_note": row.source_note} for row in rows[:4]]
        local_window_note = "有阳台参考窗口，但仍需按你所在城市/设施核对。"
    else:
        local_window_note = "这个作物没有本地阳台参考窗口；下面用通用管理 + 已找到的来源教你试种。"
    climate = None
    try:
        from .weather import resolve_city, normals
        climate_city, _ = resolve_city(province, city or county)
        if climate_city:
            climate = {"city": climate_city, "normals": normals(climate_city)}
    except Exception:
        climate = None
    return render(request, "crop_teaching.html", {
        "crop": crop, "guide": guide, "production": production, "protocols": protocols,
        "sources": sources, "compost": compost, "month": month,
        "province": province, "city": city, "county": county, "region_code": region_code,
        "local_window": local_window, "local_window_note": local_window_note, "climate": climate,
        "is_local_recommendation": bool(balcony),
    })


def api_crop_search(request):
    query = (request.GET.get("q") or "").strip().casefold()
    if not query:
        return JsonResponse({"results": []})
    from .crop_catalogs import gardening_scope
    from .models import Crop
    scope = list(gardening_scope()["crops"])
    results = []
    for crop in Crop.objects.filter(pk__in=scope).order_by("name"):
        hay = " ".join([crop.name, crop.botanical or "", *(crop.aliases or [])]).casefold()
        if query in hay:
            results.append({"key": crop.pk, "name": crop.name, "category": crop.category})
        if len(results) >= 10:
            break
    return JsonResponse({"results": results}, json_dumps_params={"ensure_ascii": False})
