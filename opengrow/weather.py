"""天气与环境：Open-Meteo 免费接口（无需密钥）。

- 城市坐标：内置主要城市表（data/city-coordinates.json，来源 Open-Meteo Geocoding）；
  缺失时在线检索兜底，结果缓存。
- 7 天预报：Open-Meteo Forecast API（模型预报，不是官方预警）。
- 历史常年值：data/climate-normals.json（Open-Meteo Archive/ERA5，2020–2024 月平均）。
- 无法联网或接口失败时返回 {"error": ...}，页面显示提示，不阻塞其他功能。
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.cache import cache

DATA = settings.BASE_DIR / "data"
FORECAST_TTL = 1800
GEOCODE_TTL = 86400 * 30
FROST_THRESHOLD_C = 0.0
HEAT_THRESHOLD_C = 35.0
WIND_THRESHOLD_KMH = 39.0  # 约 6 级风
TIMEOUT = 6


def _load(name: str):
    path = DATA / name
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _fetch_json(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "OpenGrow-demo/0.1"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def _normalize(text: str) -> str:
    return (text or "").strip().replace("市", "").replace("地区", "").replace("自治州", "")


def resolve_city(province: str, city: str = ""):
    """按省/市文本匹配内置城市表；缺失时在线检索兜底。返回 (key, meta) 或 (None, None)。"""
    coordinates = _load("city-coordinates.json")
    by_city = {row["city"]: row for row in coordinates}
    by_province = {}
    for row in coordinates:
        by_province.setdefault(row["province"], row)
    province = (province or "").strip()
    city = (city or "").strip()
    for candidate in [city, _normalize(city), _normalize(city) + "市"]:
        if candidate and candidate in by_city:
            row = by_city[candidate]
            return row["city"], row
    if city and province:
        for name, row in by_city.items():
            if _normalize(name) == _normalize(city) and row["province"] == province:
                return name, row
    if not city and province in by_province:
        row = by_province[province]
        return row["city"], row
    # 在线兜底
    if city:
        cache_key = f"weather:geocode:{province}:{city}"
        cached = cache.get(cache_key)
        if cached:
            return cached[0], cached[1]
        for query in [city + "市", city, _normalize(city) + "市"]:
            try:
                params = urllib.parse.urlencode({"name": query, "count": 5, "language": "zh", "format": "json"})
                data = _fetch_json("https://geocoding-api.open-meteo.com/v1/search?" + params)
            except Exception:
                continue
            results = [row for row in data.get("results", []) if row.get("country_code") == "CN"]
            if results:
                row = results[0]
                meta = {"city": row.get("name") or city, "province": province or row.get("admin1") or "",
                        "lat": row["latitude"], "lon": row["longitude"],
                        "source": "Open-Meteo Geocoding API"}
                cache.set(cache_key, (meta["city"], meta), GEOCODE_TTL)
                return meta["city"], meta
    return None, None


def _alerts(days):
    alerts = []
    frost = [(d["date"], d["tmin"]) for d in days if d["tmin"] is not None and d["tmin"] <= FROST_THRESHOLD_C]
    heat = [(d["date"], d["tmax"]) for d in days if d["tmax"] is not None and d["tmax"] >= HEAT_THRESHOLD_C]
    wind = [(d["date"], d["wind"]) for d in days if d["wind"] is not None and d["wind"] >= WIND_THRESHOLD_KMH]
    if frost:
        alerts.append({"kind": "frost", "label": f"霜冻风险（{len(frost)} 天最低温 ≤0℃）",
                       "detail": "夜间低于 0℃：幼苗、花期和球根需覆盖或移入室内。"})
    if heat:
        alerts.append({"kind": "heat", "label": f"高温风险（{len(heat)} 天最高温 ≥35℃）",
                       "detail": "午后遮阴、早晚补水，避免正午施肥。"})
    if wind:
        alerts.append({"kind": "wind", "label": f"大风提醒（{len(wind)} 天阵风约 6 级）",
                       "detail": "高秆作物、支架和盆花注意加固。"})
    return alerts


def forecast(city_key: str, meta: dict):
    cache_key = f"weather:forecast:{city_key}"
    cached = cache.get(cache_key)
    if cached:
        return cached
    params = urllib.parse.urlencode({
        "latitude": meta["lat"], "longitude": meta["lon"],
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max",
        "timezone": "Asia/Shanghai", "forecast_days": 7,
    })
    data = _fetch_json("https://api.open-meteo.com/v1/forecast?" + params)
    daily = data.get("daily") or {}
    days = []
    for i, date in enumerate(daily.get("time", [])):
        def pick(name):
            values = daily.get(name) or []
            return values[i] if i < len(values) else None
        days.append({"date": date, "tmax": pick("temperature_2m_max"), "tmin": pick("temperature_2m_min"),
                     "precip": pick("precipitation_sum"), "wind": pick("wind_speed_10m_max")})
    result = {"days": days, "alerts": _alerts(days)}
    cache.set(cache_key, result, FORECAST_TTL)
    return result


def normals(city_key: str):
    data = _load("climate-normals.json")
    row = data.get(city_key) or {}
    return row.get("normals") or []


def weather_for(province: str, city: str = ""):
    if not getattr(settings, "WEATHER_ENABLED", True):
        return None
    key, meta = resolve_city(province, city)
    if not key:
        return {"city": (city or province) or "未知", "error": "没有匹配到城市坐标，暂时无法显示天气。"}
    result = {"city": key, "province": meta.get("province", province),
              "source": "Open-Meteo 模型预报（非官方预警）", "normals": normals(key)}
    try:
        result.update(forecast(key, meta))
    except Exception:
        result["error"] = "天气暂不可用（接口超时或网络断开），可稍后刷新。"
    return result
