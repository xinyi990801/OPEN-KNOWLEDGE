import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import GeoDataset, GeoRegion

DATASET_KEY = "tianditu"
EDITION = "GB/T 2260 行政区划代码（年份待核）"


class Command(BaseCommand):
    help = "Load administrative regions from data/geo-regions.json. Province/city only; counties are pending."

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "geo-regions.json"
        try:
            dataset = GeoDataset.objects.get(pk=DATASET_KEY)
        except GeoDataset.DoesNotExist:
            self.stderr.write(f"missing GeoDataset {DATASET_KEY}, run seed_geo_datasets first")
            return
        records = json.loads(path.read_text(encoding="utf-8"))
        created = updated = 0
        region_by_code = {}
        for record in records:
            parent = region_by_code.get(record["parent_code"]) if record["parent_code"] else None
            if record["parent_code"] and parent is None:
                parent = GeoRegion.objects.filter(
                    dataset=dataset, edition=EDITION, code=record["parent_code"]
                ).first()
            region, is_created = GeoRegion.objects.update_or_create(
                dataset=dataset,
                edition=EDITION,
                code=record["code"],
                defaults={"name": record["name"], "level": record["level"], "parent": parent},
            )
            region_by_code[record["code"]] = region
            created += int(is_created)
            updated += int(not is_created)
        self.stdout.write(f"{created} regions added, {updated} refreshed (edition: {EDITION})")
