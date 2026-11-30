from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Evidence, ImportReceipt, Protocol, Version


class Command(BaseCommand):
    help = "删除全部科证法（大田/设施）协议，保留来源索引。适用于项目转向阳台/小家庭种植后的清理。"

    @transaction.atomic
    def handle(self, *args, **options):
        protocols = list(Protocol.objects.filter(method_id="scientific"))
        # 先清掉协议之间的 parent 引用（避免 PROTECT 外键阻塞删除）
        Protocol.objects.filter(method_id="scientific", parent__isnull=False).update(parent=None)
        # 按外键顺序清理：Evidence -> Version -> ImportReceipt -> Protocol
        version_ids = list(Version.objects.filter(protocol__in=protocols).values_list("pk", flat=True))
        evidence_deleted = Evidence.objects.filter(version_id__in=version_ids).delete()[0]
        version_deleted = Version.objects.filter(pk__in=version_ids).delete()[0]
        receipt_deleted = 0
        for p in protocols:
            receipt_deleted += ImportReceipt.objects.filter(
                identity=f"protocol:{p.pk}:1"
            ).delete()[0]
        protocol_deleted = Protocol.objects.filter(pk__in=[p.pk for p in protocols]).delete()[0]

        self.stdout.write(
            f"删除协议 {protocol_deleted} 份、版本 {version_deleted} 个、"
            f"证据 {evidence_deleted} 条、导入回执 {receipt_deleted} 条。"
        )
