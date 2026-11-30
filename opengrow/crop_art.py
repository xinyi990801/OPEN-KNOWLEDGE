"""Crop illustration registry shared by quick recommendations, catalog and detail pages."""
from __future__ import annotations

import json
from functools import lru_cache

from django.conf import settings


@lru_cache(maxsize=4)
def _load(path: str, mtime_ns: int):
    data = json.loads(open(path, encoding="utf-8").read())
    return {row["key"]: row for row in data.get("crops", [])}


def registry():
    path = settings.BASE_DIR / "data" / "crop-art-manifest.json"
    # Reload when the watcher imports a batch; an lru_cache keyed only by path
    # would keep the running --noreload server on stale art forever.
    return _load(str(path), path.stat().st_mtime_ns)


def for_crop(key):
    return registry().get(key, {})


def status_label(row):
    if not row:
        return "插画待补"
    if row.get("status") == "illustrated_draft" and row.get("asset"):
        return ""
    if row.get("status") == "review_required":
        return "名称已核对 · 插画待补"
    return "插画待补"
