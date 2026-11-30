from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop

# 小院子/房前屋后能种的果树，之前误删，恢复
RESTORE = {
    "tea": {"name": "茶树", "category": "茶及饮料作物", "botanical": "Camellia sinensis", "description": "茶档案，收录茶树种植资料。"},
    "walnut": {"name": "核桃", "category": "坚果作物", "botanical": "Juglans regia", "description": "核桃档案，收录坚果种植资料。"},
    "chestnut": {"name": "板栗", "category": "坚果作物", "botanical": "Castanea mollissima", "description": "板栗档案，收录坚果种植资料。"},
    "hazelnut": {"name": "榛", "category": "坚果作物", "botanical": "Corylus avellana", "description": "榛子档案，收录坚果种植资料。"},
}


class Command(BaseCommand):
    help = "恢复误删的小院子果树：茶树、核桃、板栗、榛。"

    @transaction.atomic
    def handle(self, *args, **options):
        for key, fields in RESTORE.items():
            Crop.objects.update_or_create(key=key, defaults=fields)
        self.stdout.write(f"恢复作物 {len(RESTORE)} 种。")
