import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from opengrow.models import Crop, CropNutrientProfile


class Command(BaseCommand):
    help = "导入作物元素需求初版（data/crop-nutrients.json）"

    def handle(self, *args, **options):
        rows = json.loads((Path(settings.BASE_DIR) / "data" / "crop-nutrients.json").read_text(encoding="utf-8"))
        count = 0
        for row in rows:
            crop = Crop.objects.filter(pk=row["crop"]).first()
            if not crop:
                continue
            CropNutrientProfile.objects.update_or_create(
                crop=crop,
                defaults={"elements": row["elements"], "note": row.get("note", ""),
                          "basis": row.get("basis", ""), "sources": row.get("sources", [])},
            )
            count += 1
        self.stdout.write(f"nutrient profiles: {count}")
