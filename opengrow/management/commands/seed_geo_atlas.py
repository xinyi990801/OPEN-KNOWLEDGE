"""Import the local DataV GeoAtlas index into GeoDataset/GeoRegion."""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import GeoDataset, GeoRegion


class Command(BaseCommand):
    help = "Import data/geo/regions-index.json into GeoDataset/GeoRegion"

    @transaction.atomic
    def handle(self, *args, **options):
        index = json.loads((settings.BASE_DIR / "data" / "geo" / "regions-index.json").read_text(encoding="utf-8"))
        dataset, _ = GeoDataset.objects.update_or_create(
            key="datav-geoatlas",
            defaults={
                "name": "阿里云 DataV.Geo Atlas 行政区划（示意）",
                "provider": "阿里云 DataV",
                "documentation_url": "https://geo.datav.aliyun.com/areas_v3/bound/",
                "kind": GeoDataset.Kind.MAP,
                "integration_status": "active",
                "license": "DataV GeoAtlas 公开接口；行政边界仅用于探索/索引，非测绘或审图成果，使用前请按官方要求核实。",
                "usage_notes": "缓存于 data/geo；以官方最新行政区划为准。",
            },
        )
        edition = "2026-11-29"
        GeoRegion.objects.filter(dataset=dataset, edition=edition).delete()
        by_code = {}
        total = 0
        for level_key, level in (("provinces", "province"), ("cities", "city"), ("counties", "county")):
            for row in index.get(level_key, []):
                region = GeoRegion.objects.create(code=str(row["code"]), name=row["name"], level=level,
                                                  dataset=dataset, edition=edition)
                by_code[str(row["code"])] = region
                total += 1
        for level_key in ("cities", "counties"):
            for row in index.get(level_key, []):
                parent = by_code.get(str(row.get("parent"))) if row.get("parent") else None
                if parent:
                    GeoRegion.objects.filter(pk=by_code[str(row["code"])].pk).update(parent=parent)
        self.stdout.write(self.style.SUCCESS(f"imported {total} regions"))
