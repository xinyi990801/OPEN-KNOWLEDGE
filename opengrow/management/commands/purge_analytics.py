from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from opengrow.models import AnalyticsEvent


class Command(BaseCommand):
    help = "删除超过保留期的匿名统计事件（默认 90 天）。"

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90)

    def handle(self, *args, **options):
        days = max(1, int(options["days"]))
        cutoff = timezone.now() - timedelta(days=days)
        deleted, _ = AnalyticsEvent.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(f"已删除 {deleted} 条 {days} 天前的匿名统计事件。")
