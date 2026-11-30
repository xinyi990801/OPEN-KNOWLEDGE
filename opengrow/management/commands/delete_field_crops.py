from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop, ImportReceipt, ProtocolSourceScan

# 大田作物类别：不适合阳台/小家庭种植，随产品方向收缩删除
FIELD_CATEGORIES = ["粮食作物", "油料作物", "纤维及糖料", "茶及饮料作物", "坚果作物", "牧草及绿肥"]


class Command(BaseCommand):
    help = "删除大田作物类别（粮食/油料/牧草/纤维糖料/坚果/茶饮），水果类保留。"

    @transaction.atomic
    def handle(self, *args, **options):
        crops = list(Crop.objects.filter(category__in=FIELD_CATEGORIES))
        # 先清掉来源扫描记录（PROTECT 外键）
        scan_deleted = ProtocolSourceScan.objects.filter(crop__in=crops).delete()[0]
        deleted = 0
        receipt_deleted = 0
        for crop in crops:
            receipt_deleted += ImportReceipt.objects.filter(identity=f"crop:{crop.key}").delete()[0]
            crop.delete()
            deleted += 1
        self.stdout.write(f"删除大田作物 {deleted} 种、来源扫描 {scan_deleted} 条、导入回执 {receipt_deleted} 条。")
