# -*- coding: utf-8 -*-
"""Fill missing province/city GeoJSON files in parallel, then build the index."""
from __future__ import annotations
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
GEO = BASE / "data" / "geo"
ROOT = "https://geo.datav.aliyun.com/areas_v3/bound"
UA = {"User-Agent": "OpenGrow-map-cache/1.0"}


def get(code):
    path = GEO / f"{code}_full.json"
    if path.exists() and path.stat().st_size > 200:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"{ROOT}/{code}_full.json", headers=UA)
            with urllib.request.urlopen(req, timeout=20) as response:
                raw = response.read()
            data = json.loads(raw)
            path.write_bytes(raw)
            return data
        except Exception:
            time.sleep(0.5 + attempt)
    return None


def bbox(feature):
    coords = (feature.get("geometry") or {}).get("coordinates")
    if not coords: return None
    xs, ys = [], []
    def walk(v):
        if not v: return
        if isinstance(v[0], (int, float)):
            xs.append(float(v[0])); ys.append(float(v[1])); return
        for i in v: walk(i)
    walk(coords)
    return [min(xs), min(ys), max(xs), max(ys)] if xs else None


def center(feature):
    p = feature.get("properties") or {}
    c = p.get("center") or p.get("centroid")
    return [float(c[0]), float(c[1])] if c and len(c) >= 2 else None


def props(f):
    return f.get("properties") or {}


def main():
    national = get("100000")
    codes = set()
    province_features = national["features"]
    for pf in province_features:
        p = props(pf); codes.add(str(p.get("adcode")))
    # Download all provinces first.
    with ThreadPoolExecutor(max_workers=10) as pool:
        list(pool.map(get, sorted(codes)))
    city_codes = set()
    for pf in province_features:
        p = props(pf); pcode = str(p.get("adcode"))
        data = get(pcode) or {}
        for cf in data.get("features", []):
            cp = props(cf)
            if cp.get("level") == "city":
                city_codes.add(str(cp.get("adcode")))
    print("province files", len(codes), "city codes", len(city_codes), flush=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {pool.submit(get, code): code for code in sorted(city_codes)}
        done = 0
        for future in as_completed(futures):
            future.result(); done += 1
            if done % 25 == 0: print("cities", done, flush=True)
    provinces, cities, counties = [], [], []
    for pf in province_features:
        p = props(pf); pcode = str(p.get("adcode"))
        province = {"code": pcode, "name": p.get("name", ""), "level": "province", "parent": None,
                    "center": center(pf), "bbox": bbox(pf), "children_num": p.get("childrenNum", 0)}
        provinces.append(province)
        data = get(pcode) or {}
        for cf in data.get("features", []):
            cp = props(cf); ccode = str(cp.get("adcode")); clevel = cp.get("level", "")
            record = {"code": ccode, "name": cp.get("name", ""), "level": clevel, "parent": pcode,
                      "parent_name": province["name"], "center": center(cf), "bbox": bbox(cf),
                      "children_num": cp.get("childrenNum", 0)}
            if clevel == "city":
                cities.append(record)
                city_data = get(ccode) or {}
                for qf in city_data.get("features", []):
                    qp = props(qf)
                    counties.append({"code": str(qp.get("adcode")), "name": qp.get("name", ""),
                                     "level": "county", "parent": ccode, "parent_name": record["name"],
                                     "province": pcode, "province_name": province["name"],
                                     "center": center(qf), "bbox": bbox(qf)})
            else:
                counties.append({"code": ccode, "name": cp.get("name", ""), "level": "county",
                                 "parent": pcode, "parent_name": province["name"], "province": pcode,
                                 "province_name": province["name"], "center": center(cf), "bbox": bbox(cf)})
    out = {"source": {"name": "阿里云 DataV.Geo Atlas", "url": ROOT,
                      "note": "行政边界用于地区探索与知识索引，非测绘/审图成果；以官方最新区划为准。"},
           "provinces": provinces, "cities": cities, "counties": counties,
           "stats": {"provinces": len(provinces), "cities": len(cities), "counties": len(counties),
                     "files": len(list(GEO.glob('*_full.json')))}}
    (GEO / "regions-index.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    (GEO / "SOURCE.json").write_text(json.dumps(out["source"], ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["stats"], ensure_ascii=False), flush=True)

if __name__ == "__main__":
    main()
