"""Small-yard / community-garden recommendations.

Outdoor logic only: never reuse the balcony pot/2–5h windows.

Rules:
- a crop is recommended only when the nearest climate-city monthly mean is
  within its outdoor temperature range;
- cold-sensitive crops are excluded when the month is too cold;
- seasonal claims only come from protocol windows explicitly marked
  露地/庭院/小院; otherwise the card says "按当地气候核对";
- missing temperature profiles use a category-level conservative guard, and
  say so on the card instead of pretending to be exact.
"""
from __future__ import annotations

import json
from functools import lru_cache

from django.conf import settings

from .balcony import CITY_PROVINCE, CROP_CLIMATE, city_climate
from .models import Crop


@lru_cache(maxsize=1)
def yard_items():
    path = settings.BASE_DIR / "data" / "yard-crops.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def checked_outdoor_windows():
    path = settings.BASE_DIR / "data" / "balcony-checked-windows.json"
    return json.loads(path.read_text(encoding="utf-8"))


CATEGORY_GUARDS = {
    "茄果类": (15, 32, True),
    "瓜类": (15, 32, True),
    "豆类": (10, 30, True),
    "水果类": (8, 32, False),
    "叶菜类": (3, 26, False),
    "甘蓝及花菜类": (3, 26, False),
    "根茎薯芋类": (5, 28, False),
    "葱蒜及香辛类": (2, 28, False),
    "木本花卉": (3, 32, False),
    "藤本花卉": (3, 32, False),
    "草本花卉": (3, 30, False),
    "球根花卉": (-2, 28, False),
    "兰科花卉": (10, 30, True),
    "观叶及多肉": (5, 32, False),
    "观赏水生植物": (10, 32, True),
}


def _profile(crop, key):
    profile = CROP_CLIMATE.get(key)
    if profile:
        return profile, False
    low, high, tender = CATEGORY_GUARDS.get(crop.category, (3, 30, False))
    return {"temp_min": low, "temp_max": high, "frost_tender": tender,
            "note": "温度按作物类别保守估计"}, True


def _outdoor_window(key, province):
    row = checked_outdoor_windows().get(key, {}).get(province)
    if not row:
        return None
    protocols = row.get("protocols") or []
    if not any(term in protocol for protocol in protocols for term in ("露地", "庭院", "小院")):
        return None
    return row


def summary(city, month, limit=10):
    province = CITY_PROVINCE.get(city or "", "")
    climate = city_climate(city, month) if city else None
    temp = climate.get("temp") if climate else None
    items, excluded = [], 0
    for order, meta in enumerate(yard_items()):
        crop = Crop.objects.filter(pk=meta["key"]).first()
        if not crop:
            continue
        profile, estimated = _profile(crop, crop.pk)
        low, high = profile.get("temp_min"), profile.get("temp_max")
        if temp is not None:
            too_cold = low is not None and temp < low
            if profile.get("frost_tender") and temp < 5:
                too_cold = True
            too_hot = high is not None and temp > high
            if too_cold or too_hot:
                excluded += 1
                continue
        window = _outdoor_window(crop.pk, province)
        months = window.get("months", []) if window else []
        if months:
            in_season = month in months
            season_label = "室外当季（有来源）" if in_season else "非室外当季 / 按当地核对"
        else:
            in_season = False
            season_label = "按当地气候核对"
        items.append({
            "key": crop.pk,
            "name": crop.name,
            "category": meta["group"],
            "pot": "菜床/地栽" if meta["group"] not in ("小院花卉", "小院果树", "小院水景") else "固定种植位",
            "method": "按室外种法核对",
            "how": meta.get("reason", ""),
            "reason": meta.get("reason", ""),
            "sun_min": meta.get("sun_min", 3),
            "support": meta.get("support", False),
            "in_season": in_season,
            "season_label": season_label,
            "outdoor_source": (window or {}).get("source", ""),
            "outdoor_protocols": (window or {}).get("protocols", []),
            "temp_min": low,
            "temp_max": high,
            "temp_estimated": estimated,
            "order": order,
        })
    items.sort(key=lambda item: (0 if item["in_season"] else 1, item["order"]))
    if temp is None:
        note = "没有匹配到内置气候城市，下面的推荐只按室外类型和季节来源给出；种前必须核对当地温度。"
    elif excluded:
        note = f"参考气候城市本月室外均温约 {temp}℃，已排除 {excluded} 种不耐低温/高温的作物；留下的仍要按当地天气核对。"
    else:
        note = f"参考气候城市本月室外均温约 {temp}℃，下面作物的温度范围都匹配；仍要按当地霜冻、风雨和排水核对。"
    return {"city": city, "month": month, "temp": temp, "items": items[:limit], "excluded": excluded, "note": note}


def recommendations(city, month, limit=10):
    return summary(city, month, limit)["items"]


def groups(city, month):
    data = summary(city, month)
    return [{"label": "小院/社区推荐（室外）", "items": data["items"]}]


def note(city, month):
    return summary(city, month)["note"]
