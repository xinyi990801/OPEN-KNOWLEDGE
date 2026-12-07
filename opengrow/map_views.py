"""Planting map: region exploration APIs and page shell."""
from __future__ import annotations

from django.http import JsonResponse
from django.shortcuts import render

from . import analytics, geoatlas, weather
from .models import AnalyticsEvent


def explore(request):
    analytics.record(request, AnalyticsEvent.Kind.MAP_VIEW)
    stats = geoatlas.GEO_STATS()
    return render(request, "map.html", {
        "stats": stats,
        "source": geoatlas.index().get("source", {}),
    })


def api_children(request, code):
    collection = geoatlas.simplified_collection(str(code))
    if not collection:
        return JsonResponse({"error": "没有这个地区的下一级边界数据。"}, status=404)
    response = JsonResponse(collection, json_dumps_params={"ensure_ascii": False})
    response["Cache-Control"] = "public, max-age=3600"
    return response


def _remember_location(request, payload):
    knowledge = payload.get("knowledge") or {}
    province = (payload.get("province") or {}).get("name", "")
    city = knowledge.get("climate_city") or (payload.get("city") or {}).get("name", "")
    county = (payload.get("county") or {}).get("name", "")
    if city.endswith("市"):
        city = city[:-1]
    if city:
        request.session["quick_location"] = {
            "city": city, "province": province, "county": county,
            "region_code": (payload.get("region") or {}).get("code", ""),
        }


def api_region(request, code):
    payload = geoatlas.region_payload(str(code))
    if not payload:
        return JsonResponse({"error": "没有找到这个地区。"}, status=404)
    _remember_location(request, payload)
    return JsonResponse(payload, json_dumps_params={"ensure_ascii": False})


def region_crops(request, code):
    analytics.record(request, AnalyticsEvent.Kind.MAP_VIEW, path=request.path)
    payload = geoatlas.region_crops(str(code))
    if not payload:
        return render(request, "map_crops.html", {"region": None, "items": [], "all_months": []}, status=404)
    _remember_location(request, payload)
    return render(request, "map_crops.html", {
        "region": payload.get("region"), "province": payload.get("province"),
        "city": payload.get("city"), "climate_city": payload.get("climate_city"),
        "items": payload.get("items", []), "all_months": payload.get("all_months", []),
    })


def api_weather(request, code):
    payload = geoatlas.region_payload(str(code))
    if not payload:
        return JsonResponse({"error": "没有找到这个地区。"}, status=404)
    province = (payload.get("province") or {}).get("name", "")
    city = (payload.get("city") or {}).get("name", "")
    if not city and payload.get("county"):
        city = (payload["county"].get("parent_name") or "")
    data = weather.weather_for(province, city) if province else None
    return JsonResponse({"weather": data, "province": province, "city": city,
                         "source": "Open-Meteo；模型预报不是官方预警"},
                        json_dumps_params={"ensure_ascii": False})


def api_search(request):
    query = (request.GET.get("q") or "").strip()
    return JsonResponse({"results": geoatlas.search(query, limit=24)},
                        json_dumps_params={"ensure_ascii": False})


def api_reverse(request):
    try:
        lat = float(request.GET.get("lat", ""))
        lng = float(request.GET.get("lng", ""))
    except (TypeError, ValueError):
        return JsonResponse({"error": "需要 lat 和 lng。"}, status=400)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return JsonResponse({"error": "坐标超出范围。"}, status=400)
    result = geoatlas.reverse(lat, lng)
    province = result.get("province")
    city = result.get("city")
    county = result.get("county")
    selected = county or city or province
    payload = {"matched": result.get("matched"), "method": result.get("method"),
               "latitude": lat, "longitude": lng,
               "province": province, "city": city, "county": county}
    if selected:
        detail = geoatlas.region_payload(selected.get("code"))
        payload["detail"] = detail
    return JsonResponse(payload, json_dumps_params={"ensure_ascii": False})
