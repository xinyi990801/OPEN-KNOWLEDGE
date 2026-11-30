import json
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from opengrow.crop_catalogs import gardening_scope
from opengrow.models import Crop, ProtocolSourceScan


class Command(BaseCommand):
    help = "Load the protocol source research archive into the database without creating protocol versions."

    @transaction.atomic
    def handle(self, *args, **options):
        archive = json.loads((settings.BASE_DIR / "data" / "protocol-source-scan.json").read_text(encoding="utf-8"))
        scope = set(gardening_scope()["crops"])
        crops = {key: scan for key, scan in archive["crops"].items() if key in scope}
        known = set(Crop.objects.filter(pk__in=crops).values_list("pk", flat=True))
        if missing := set(crops) - known:
            raise CommandError("先导入作物档案。找不到的作物：" + "、".join(sorted(missing)))
        checked = date.fromisoformat(archive["checked_on"])
        written = 0
        for key, scan in crops.items():
            if ProtocolSourceScan.objects.filter(crop_id=key, checked_on__gt=checked).exists():
                continue
            ProtocolSourceScan.objects.update_or_create(crop_id=key, defaults={
                "checked_on": checked, "registry_url": archive["registry"],
                "results_per_term_limit": archive["results_per_term_limit"],
                "terms": scan["terms"], "registry_candidates": scan["registry"], "guides": scan["guides"],
            })
            written += 1
        self.stdout.write(f"已保存 {written} 份作物协议检索记录。")
