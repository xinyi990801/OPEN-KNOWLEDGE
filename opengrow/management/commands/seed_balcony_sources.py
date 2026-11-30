import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Source


class Command(BaseCommand):
    help = "录入阳台香草观赏作物检索出的权威来源（幂等，get_or_create）。数据源 data/sources-balcony-herb.json。"

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "sources-balcony-herb.json"
        rows = json.loads(path.read_text(encoding="utf-8"))
        created = 0
        for row in rows:
            key = row.pop("key")
            _, was_created = Source.objects.get_or_create(pk=key, defaults=row)
            created += int(was_created)
        self.stdout.write(f"{created} 条来源新增，{len(rows)} 条总计（已存在的跳过）")
