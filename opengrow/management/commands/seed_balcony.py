import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import BalconyCrop, BalconyWindow, Crop


class Command(BaseCommand):
    help = "Seed balcony crop metadata and regional windows from data/balcony-crops.json."

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "balcony-crops.json"
        rows = json.loads(path.read_text(encoding="utf-8"))
        checked_path = settings.BASE_DIR / "data" / "balcony-checked-windows.json"
        checked = json.loads(checked_path.read_text(encoding="utf-8")) if checked_path.exists() else {}
        created = 0
        window_count = 0
        curated_keys = []
        for row in rows:
            key = row.pop("crop")
            curated_keys.append(key)
            windows = row.pop("windows", {})
            row.pop("checked_regions", None)
            crop_checked = checked.get(key, {})
            crop = Crop.objects.get(pk=key)
            balcony, was_created = BalconyCrop.objects.update_or_create(
                crop=crop,
                defaults={
                    "traits": row["traits"],
                    "sun_hours_min": row.get("sun_hours_min", 2),
                    "needs_support": row.get("needs_support", False),
                    "reason": row.get("reason", ""),
                    "recommendation": row.get("recommendation", {}),
                    "active": True,
                },
            )
            created += int(was_created)
            for region, months in windows.items():
                info = crop_checked.get(region, {})
                source = "checked" if info else ("default" if region == "default" else "default")
                BalconyWindow.objects.update_or_create(
                    balcony=balcony, region=region,
                    defaults={"months": months, "source": source,
                              "source_note": info.get("source", ""),
                              "source_url": info.get("url", "")},
                )
                window_count += 1
            # 配置里删掉的地区同步清掉，避免旧窗口残留
            balcony.windows.exclude(region__in=windows.keys()).delete()
        # Rows removed from the curated file must not remain selectable.
        BalconyCrop.objects.exclude(crop_id__in=curated_keys).update(active=False)
        self.stdout.write(f"{created} balcony crops added, {len(rows)} metadata rows, "
                          f"{window_count} windows seeded")
