import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop


class Command(BaseCommand):
    help = "补齐缺失的作物学名与描述（仅填空值，不覆盖已有）。数据源 data/crop-botanical-fill.json。"

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "crop-botanical-fill.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("_comment", None)

        filled_botanical = filled_desc = 0
        missing_keys = []
        for key, fields in data.items():
            try:
                crop = Crop.objects.get(key=key)
            except Crop.DoesNotExist:
                missing_keys.append(key)
                continue
            if not crop.botanical and fields.get("botanical"):
                crop.botanical = fields["botanical"]
                filled_botanical += 1
            if not crop.description and fields.get("description"):
                crop.description = fields["description"]
                filled_desc += 1
            crop.save(update_fields=["botanical", "description"])

        # 覆盖检查：库里还有多少空值
        still_empty = Crop.objects.filter(botanical="").count()
        self.stdout.write(
            f"补学名 {filled_botanical} 条、描述 {filled_desc} 条；"
            f"数据里缺失的 key {len(missing_keys)} 个：{missing_keys[:10]}；"
            f"库内仍缺学名 {still_empty} 条"
        )
