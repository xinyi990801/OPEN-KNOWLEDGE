from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import GardeningGuide


class Command(BaseCommand):
    help = "Load reviewed gardening guide Markdown shipped in data/gardening-guides."

    @transaction.atomic
    def handle(self, *args, **options):
        folder = Path(settings.BASE_DIR) / "data" / "gardening-guides"
        count = 0
        for path in sorted(folder.glob("*.md")):
            markdown = path.read_text(encoding="utf-8")
            heading = markdown.splitlines()[0] if markdown else ""
            if not heading.startswith("# "):
                raise RuntimeError(f"缺少一级标题：{path.name}")
            GardeningGuide.objects.update_or_create(
                key=path.stem,
                defaults={"title": heading[2:].strip(), "markdown": markdown,
                          "vault_path": f"data/gardening-guides/{path.name}"},
            )
            count += 1
        self.stdout.write(f"已导入 {count} 篇园艺指南。")
