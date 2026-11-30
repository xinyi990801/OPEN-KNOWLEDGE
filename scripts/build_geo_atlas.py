"""Build local administrative GeoJSON cache from DataV GeoAtlas.

The files are for discovery/education boundaries, not surveying or official
cartography. Source is recorded in data/geo/SOURCE.json.
"""
from __future__ import annotations
import json, os, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
GEO = BASE / "data" / "geo"
GEO.mkdir(parents=True, exist_ok=True)
ROOT = "https://geo.datav.aliyun.com/areas_v3/bound"
UA = {"User-Agent": "OpenGrow-map-cache/1.0"}


def fetch(code: str) -> dict | None:
    path = GEO / f"{code}_full.json"
    if path.exists() and path.stat().st_size > 200:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    url = f"{ROOT}/{code}_full.json"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as response:
                raw = response.read()
            data = json.loads(raw)
            path.write_bytes(raw)
            return data
        except Exception:
            time.sleep(1 + attempt)
    return None


def bbox(feature: dict) -> list[float] | None:
    geom = feature.get("geometry") or {}
    coords = geom.get("coordinates")
    if not coords:
        return None
    xs, ys = [], []

    def walk(value):
        if not value:
            return
        if isinstance(value[0], (int, float)):
            xs.append(float(value[0])); ys.append(float(value[1])); return
        for item in value:
            walk(item)
    walk(coords)
    if not xs:
        return None
    return [min(xs), min(ys), max(xs), max(ys)]


def center(feature: dict) -> list[float] | None:
    p = feature.get("properties") or {}
    c = p.get("center") or p.get("centroid")
    if c and len(c) >= 2:
        return [float(c[0]), float(c[1])]
    return None


def props(feature: dict) -> dict:
    return feature.get("properties") or {}


def main():
    national = fetch("100000")
    if not national:
        raise SystemExit("national GeoJSON missing")
    provinces, cities, counties = [], [], []
    province_features = national["features"]
    for feature in province_features:
        p = props(feature)
        code = str(p.get("adcode"))
        province = {"code": code, "name": p.get("name", ""), "level": "province",
                    "parent": None, "center": center(feature), "bbox": bbox(feature),
                    "children_num": p.get("childrenNum", 0)}
        provinces.append(province)
        province_data = fetch(code)
        if not province_data:
            continue
        for child in province_data.get("features", []):
            cp = props(child)
            child_code = str(cp.get("adcode"))
            child_level = cp.get("level", "")
            record = {"code": child_code, "name": cp.get("name", ""), "level": child_level,
                      "parent": code, "parent_name": province["name"],
                      "center": center(child), "bbox": bbox(child),
                      "children_num": cp.get("childrenNum", 0)}
            if child_level == "city":
                cities.append(record)
                city_data = fetch(child_code)
                if city_data:
                    for county in city_data.get("features", []):
                        qp = props(county)
                        counties.append({"code": str(qp.get("adcode")), "name": qp.get("name", ""),
                                         "level": "county", "parent": child_code,
                                         "parent_name": record["name"], "province": code,
                                         "province_name": province["name"], "center": center(county),
                                         "bbox": bbox(county)})
            else:
                # Direct-controlled municipalities and special regions: children are county-level.
                counties.append({"code": child_code, "name": cp.get("name", ""), "level": "county",
                                 "parent": code, "parent_name": province["name"], "province": code,
                                 "province_name": province["name"], "center": center(child),
                                 "bbox": bbox(child)})
    out = {
        "source": {"name": "阿里云 DataV.Geo Atlas", "url": ROOT,
                   "note": "行政边界用于地区探索与知识索引，非测绘/审图成果；以官方最新区划为准。"},
        "provinces": provinces, "cities": cities, "counties": counties,
        "stats": {"provinces": len(provinces), "cities": len(cities), "counties": len(counties),
                  "files": len(list(GEO.glob('*_full.json')))},
    }
    (GEO / "regions-index.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (GEO / "SOURCE.json").write_text(json.dumps(out["source"], ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["stats"], ensure_ascii=False))


if __name__ == "__main__":
    main()
