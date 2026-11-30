"""Local administrative atlas for the planting map.

Source: DataV GeoAtlas boundaries, cached under data/geo. These boundaries are
for exploration and knowledge indexing, not surveying or official cartography.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from django.conf import settings

GEO_DIR = settings.BASE_DIR / "data" / "geo"
INDEX_PATH = GEO_DIR / "regions-index.json"
ALIASES = {"北京": "北京市", "上海": "上海市", "天津": "天津市", "重庆": "重庆市",
           "香港": "香港特别行政区", "澳门": "澳门特别行政区", "台湾": "台湾省"}


def _load(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@lru_cache(maxsize=1)
def index():
    data = _load(INDEX_PATH) or {"provinces": [], "cities": [], "counties": [], "stats": {}}
    lookup = {}
    for level in ("provinces", "cities", "counties"):
        for row in data.get(level, []):
            copy = dict(row)
            copy["key"] = f"{copy.get('level', level[:-1])}:{copy.get('code')}"
            lookup[str(copy["code"])] = copy
    data["lookup"] = lookup
    return data


@lru_cache(maxsize=1)
def GEO_STATS():
    data = index()
    return data.get("stats") or {"provinces": len(data.get("provinces", [])),
                                  "cities": len(data.get("cities", [])),
                                  "counties": len(data.get("counties", []))}


def get_region(code: str):
    return index()["lookup"].get(str(code))


def ancestors(code: str):
    row = get_region(code)
    result = []
    seen = set()
    while row and row.get("parent") and row["parent"] not in seen:
        seen.add(row["parent"])
        parent = get_region(row["parent"])
        if not parent:
            break
        result.append(parent)
        row = parent
    return list(reversed(result))


def children(code: str):
    data = index()
    code = str(code)
    rows = []
    for level in ("provinces", "cities", "counties"):
        rows.extend(row for row in data.get(level, []) if str(row.get("parent")) == code)
    if rows:
        return rows
    # If index is incomplete fall back to the downloaded raw file.
    collection = feature_collection(code)
    return [feature_props(feature) for feature in (collection or {}).get("features", [])]


def _rdp(points, tolerance):
    if len(points) <= 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        if end <= start + 1:
            continue
        ax, ay = points[start][0], points[start][1]
        bx, by = points[end][0], points[end][1]
        dx, dy = bx - ax, by - ay
        norm = (dx * dx + dy * dy) ** 0.5 or 1e-12
        best_dist, best_idx = 0, None
        for idx in range(start + 1, end):
            px, py = points[idx][0], points[idx][1]
            dist = abs(dy * px - dx * py + bx * ay - by * ax) / norm
            if dist > best_dist:
                best_dist, best_idx = dist, idx
        if best_idx is not None and best_dist > tolerance:
            keep[best_idx] = True
            stack.append((start, best_idx))
            stack.append((best_idx, end))
    return [point for point, flag in zip(points, keep) if flag]


def _open_ring(ring):
    points = list(ring)
    closed = len(points) > 1 and points[0] == points[-1]
    if closed:
        points = points[:-1]
    while len(points) > 1 and points[-1] == points[0]:
        points = points[:-1]
    deduped = []
    for point in points:
        if not deduped or point != deduped[-1]:
            deduped.append(point)
    return deduped, closed


def _simplify_geometry(geometry, tolerance):
    if not geometry:
        return geometry
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "Polygon":
        rings = []
        for ring in coords:
            if not ring:
                continue
            points, closed = _open_ring(ring)
            simple = _rdp(points, tolerance)
            if closed and simple:
                simple = simple + [simple[0]]
            if len(simple) >= 4:
                rings.append(simple)
        return {"type": "Polygon", "coordinates": rings}
    if kind == "MultiPolygon":
        polygons = []
        for poly in coords:
            rings = []
            for ring in poly:
                if not ring:
                    continue
                points, closed = _open_ring(ring)
                simple = _rdp(points, tolerance)
                if closed and simple:
                    simple = simple + [simple[0]]
                if len(simple) >= 4:
                    rings.append(simple)
            if rings:
                polygons.append(rings)
        return {"type": "MultiPolygon", "coordinates": polygons}
    return geometry


def simplified_collection(code: str):
    """A cached simplified collection for map display; reverse geocoding keeps originals."""
    path = GEO_DIR / "simplified" / f"{code}_full.json"
    cached = _load(path)
    if cached:
        return cached
    data = feature_collection(code)
    if not data:
        return None
    tolerance = 0.02 if str(code) == "100000" else 0.008
    features = []
    for feature in data.get("features", []):
        features.append({**feature, "geometry": _simplify_geometry(feature.get("geometry"), tolerance)})
    out = {**data, "features": features}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out


def feature_collection(code: str):
    path = GEO_DIR / f"{code}_full.json"
    data = _load(path)
    if not data:
        return None
    return data


def feature_for(code: str):
    """Find a feature by adcode in its own or parent's file."""
    code = str(code)
    own = feature_collection(code)
    if own:
        for feature in own.get("features", []):
            if str(feature_props(feature).get("code")) == code:
                return feature
    row = get_region(code)
    if row and row.get("parent"):
        parent = feature_collection(row["parent"])
        for feature in (parent or {}).get("features", []):
            if str(feature_props(feature).get("code")) == code:
                return feature
    if row and row.get("level") == "province":
        national = feature_collection("100000")
        for feature in (national or {}).get("features", []):
            if str(feature_props(feature).get("code")) == code:
                return feature
    return None


def feature_props(feature):
    props = feature.get("properties") or {}
    return {"code": str(props.get("adcode", "")), "name": props.get("name", ""),
            "level": props.get("level", ""), "center": props.get("center") or props.get("centroid"),
            "children_num": props.get("childrenNum", 0), "parent": (props.get("parent") or {}).get("adcode")}


def normalize(text: str):
    value = (text or "").strip().casefold()
    for suffix in ("特别行政区", "维吾尔自治区", "壮族自治区", "回族自治区", "自治区", "自治州", "地区", "省", "市", "区", "县", "旗"):
        value = value.replace(suffix, "")
    return value


def search(query: str, limit: int = 20):
    q = normalize(query)
    if not q:
        return []
    data = index()
    scored = []
    for level, label in (("provinces", "省级"), ("cities", "市级"), ("counties", "县级")):
        for row in data.get(level, []):
            name = normalize(row.get("name", ""))
            if not name:
                continue
            if name == q:
                score = 0
            elif name.startswith(q):
                score = 1
            elif q in name:
                score = 2
            elif q in normalize(row.get("parent_name", "")):
                score = 3
            else:
                continue
            scored.append((score, level, row))
    scored.sort(key=lambda item: (item[0], {"provinces": 0, "cities": 1, "counties": 2}[item[1]], item[2].get("name", "")))
    out = []
    for _, level, row in scored[:limit]:
        item = dict(row)
        item["level_label"] = {"provinces": "省级", "cities": "市级", "counties": "县级"}[level]
        item["display"] = " · ".join(x for x in (row.get("name"), row.get("parent_name")) if x)
        out.append(item)
    return out


def _point_in_ring(lng, lat, ring):
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def point_in_geometry(lng, lat, geometry):
    if not geometry:
        return False
    kind = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if kind == "Polygon":
        return _point_in_ring(lng, lat, coords[0]) if coords else False
    if kind == "MultiPolygon":
        return any(_point_in_ring(lng, lat, poly[0]) for poly in coords if poly)
    return False


def _bbox_contains(box, lng, lat):
    if not box or len(box) < 4:
        return False
    return box[0] <= lng <= box[2] and box[1] <= lat <= box[3]


def _haversine(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, [a[1], a[0], b[1], b[0]])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def nearest_region(lat, lng):
    data = index()
    candidates = []
    for row in data.get("counties", []):
        center = row.get("center")
        if center and _bbox_contains(row.get("bbox"), lng, lat):
            candidates.append((_haversine([lng, lat], center), row))
    if not candidates:
        for row in data.get("cities", []):
            center = row.get("center")
            if center:
                candidates.append((_haversine([lng, lat], center), row))
    if not candidates:
        return None
    return min(candidates, key=lambda item: item[0])[1]


def reverse(lat: float, lng: float):
    """Point → province/city/county via local polygons; nearest fallback if outside."""
    data = index()
    # Prefer exact county polygons containing the point.
    county_candidates = [row for row in data.get("counties", []) if _bbox_contains(row.get("bbox"), lng, lat)]
    for row in sorted(county_candidates, key=lambda r: _haversine([lng, lat], r.get("center") or [lng, lat])):
        parent = feature_collection(row.get("parent"))
        for feature in (parent or {}).get("features", []):
            props = feature_props(feature)
            if props["code"] == str(row["code"]) and point_in_geometry(lng, lat, feature.get("geometry")):
                city = get_region(row.get("parent")) or {}
                province = get_region(row.get("province"))
                return {"matched": True, "method": "county-polygon",
                        "province": province, "city": city if city.get("level") == "city" else None,
                        "county": row, "latitude": lat, "longitude": lng}
    # Province polygon fallback.
    for row in data.get("provinces", []):
        if not _bbox_contains(row.get("bbox"), lng, lat):
            continue
        feature = feature_for(str(row["code"]))
        if feature and point_in_geometry(lng, lat, feature.get("geometry")):
            return {"matched": True, "method": "province-polygon", "province": row,
                    "city": None, "county": None, "latitude": lat, "longitude": lng}
    nearest = nearest_region(lat, lng)
    if nearest:
        province = get_region(nearest.get("province")) or get_region(nearest.get("parent"))
        city = get_region(nearest.get("parent")) if nearest.get("level") == "county" else nearest
        return {"matched": False, "method": "nearest", "province": province, "city": city,
                "county": nearest if nearest.get("level") == "county" else None,
                "latitude": lat, "longitude": lng}
    return {"matched": False, "method": "none", "province": None, "city": None, "county": None,
            "latitude": lat, "longitude": lng}


def crop_recommendations(province, city, row, month=None):
    """当前地区/最近气候城市的阳台推荐，复用现有推荐算法，不另造数据。"""
    from django.utils import timezone
    month = month or timezone.localdate().month
    province_name = (province or {}).get("name", "")
    city_name = (city or {}).get("name", "")
    if not city_name and (row or {}).get("level") != "province":
        city_name = (row or {}).get("name", "")
    try:
        from .weather import resolve_city
        from .balcony import CITY_CLIMATE, rank_crops
        from .plan_guides import guide_for
        from .views import production_index
        from .models import Crop
        from .crop_art import for_crop as crop_art, status_label as art_status_label
        from .crop_visibility import is_visible
        climate_city, _ = resolve_city(province_name, city_name)
        if not climate_city or climate_city not in CITY_CLIMATE:
            return {"city": "", "month": month, "items": []}
        ranked, _, _ = rank_crops(climate_city, month, 2, True, mode="easy", goals=set())
        prod = production_index()
        items = []
        for item in ranked[:10]:
            crop = Crop.objects.filter(pk=item["key"]).first()
            if not crop or not is_visible(crop.pk):
                continue
            guide = guide_for(crop)
            method_label = next((label for key, label, _ in guide["methods"] if key == guide["recommend"]), "")
            how = (prod.get(item["key"]) or {}).get("planting") or guide.get("care") or ""
            art = crop_art(item["key"])
            items.append({"key": item["key"], "name": item["name"], "category": crop.category,
                          "pot": guide.get("potText", ""), "method": method_label,
                          "how": how[:90], "in_season": item["in_season"],
                          "art": art.get("asset") or "", "art_label": art_status_label(art)})
        return {"city": climate_city, "month": month, "items": items}
    except Exception:
        return {"city": "", "month": month, "items": []}


def region_crops(code: str):
    """All crops with at least one suitable month for the nearest climate city."""
    payload = region_payload(code)
    if not payload:
        return None
    province = payload.get("province") or {}
    city = payload.get("city") or {}
    row = payload.get("region") or {}
    try:
        from .weather import resolve_city
        from .balcony import CITY_CLIMATE, rank_crops
        from .plan_guides import guide_for
        from .views import production_index
        from .models import Crop
        from .crop_art import for_crop as crop_art, status_label as art_label
        from .crop_visibility import is_visible
        location_city = city.get("name", "")
        if not location_city and row.get("level") != "province":
            location_city = row.get("name", "")
        climate_city, _ = resolve_city(province.get("name", ""), location_city)
        if not climate_city or climate_city not in CITY_CLIMATE:
            return {**payload, "climate_city": "", "all_months": [], "items": []}
        found = {}
        prod = production_index()
        for month in range(1, 13):
            ranked, _, _ = rank_crops(climate_city, month, 2, True, mode="easy", goals=set())
            for item in ranked[:7]:
                found.setdefault(item["key"], {"months": set(), "item": item})["months"].add(month)
        items = []
        for key, info in found.items():
            crop = Crop.objects.filter(pk=key).first()
            if not crop or not is_visible(crop.pk):
                continue
            guide = guide_for(crop)
            method_label = next((label for k, label, _ in guide["methods"] if k == guide["recommend"]), "")
            how = (prod.get(key) or {}).get("planting") or guide.get("care") or ""
            art = crop_art(key)
            items.append({"key": key, "name": crop.name, "category": crop.category,
                          "months": sorted(info["months"]), "pot": guide.get("potText", ""),
                          "method": method_label, "how": how[:100],
                          "art": art.get("asset") or "", "art_label": art_label(art)})
        items.sort(key=lambda x: (-len(x["months"]), x["name"]))
        return {**payload, "climate_city": climate_city, "items": items,
                "all_months": list(range(1, 13))}
    except Exception:
        return {**payload, "climate_city": "", "all_months": [], "items": []}


def region_payload(code: str):
    row = get_region(code)
    if not row:
        return None
    province = row if row.get("level") == "province" else get_region(row.get("province")) or get_region(row.get("parent"))
    city = row if row.get("level") == "city" else (get_region(row.get("parent")) if row.get("level") == "county" else None)
    # For municipalities county parent is province; don't call it a city.
    if city and city.get("level") == "province":
        city = None
    payload = {"region": row, "province": province, "city": city,
               "county": row if row.get("level") == "county" else None,
               "ancestors": ancestors(code), "source": index().get("source", {}),
               "children_count": len(children(code))}
    payload["feature"] = feature_for(code)
    payload["knowledge"] = knowledge_brief(province, city, row)
    rec = crop_recommendations(province, city, row)
    payload["crop_recommendations"] = rec
    try:
        from .yard import summary as yard_summary
        from .crop_art import for_crop as crop_art, status_label as art_label
        yd = yard_summary(rec.get("city", ""), rec.get("month"))
        yard_items = []
        for item in yd["items"]:
            art = crop_art(item["key"])
            item = dict(item)
            item["art"] = art.get("asset") or ""
            item["art_label"] = art_label(art)
            yard_items.append(item)
        payload["yard_crop_recommendations"] = {"city": rec.get("city", ""), "month": rec.get("month"),
                                                "items": yard_items, "note": yd.get("note", "")}
    except Exception:
        payload["yard_crop_recommendations"] = {"city": rec.get("city", ""), "month": rec.get("month"), "items": []}
    return payload


def knowledge_brief(province, city, row):
    """Small, honest linkage. Empty when no local protocol/climate exists."""
    province_name = (province or {}).get("name", "")
    city_name = (city or {}).get("name", "")
    if not city_name and (row or {}).get("level") != "province":
        city_name = (row or {}).get("name", "")
    result = {"protocol_count": 0, "has_climate": False, "climate_city": "", "normals": []}
    try:
        from .views import public_latest
        qs = public_latest().filter(document__region__province=province_name)
        if city_name:
            qs = qs.filter(document__region__city=city_name)
        result["protocol_count"] = qs.count()
    except Exception:
        pass
    try:
        from .weather import resolve_city, normals
        key, meta = resolve_city(province_name, city_name)
        if key:
            result["has_climate"] = True
            result["climate_city"] = key
            result["normals"] = normals(key)
    except Exception:
        pass
    return result
