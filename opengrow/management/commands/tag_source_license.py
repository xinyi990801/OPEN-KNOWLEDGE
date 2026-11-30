import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Source

# 按来源类型标注授权口径。标准号 DB/GB 系列为政府公开发布标准，可公开查阅；
# 知耕收录的是逐字段摘录+章节定位（非搬运全文），全文转载授权仍需逐条确认。
KIND_LICENSE = {
    "local_standard": "政府公开地方标准，可公开查阅；全文转载授权待核实",
    "national_standard": "政府公开国家标准，可公开查阅；全文转载授权待核实",
    "guidance": "公开技术指导意见，可公开查阅；转载授权待核实",
    "portal": "公开平台入口，链接可访问",
}


class Command(BaseCommand):
    help = "按来源类型分类标注 license 授权口径（可复跑，幂等）。"

    @transaction.atomic
    def handle(self, *args, **options):
        changed = 0
        for kind, license_text in KIND_LICENSE.items():
            qs = Source.objects.filter(kind=kind)
            updated = qs.update(license=license_text)
            changed += updated
            self.stdout.write(f"{kind}: {updated} 条 → {license_text}")
        # 兜底：任何未覆盖的类型保持原值不动，仅报告
        untouched = Source.objects.exclude(kind__in=KIND_LICENSE.keys()).count()
        self.stdout.write(f"共更新 {changed} 条；未覆盖类型 {untouched} 条保持不变")
