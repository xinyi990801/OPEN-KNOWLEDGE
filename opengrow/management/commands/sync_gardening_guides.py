from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from opengrow.models import GardeningGuide


GUIDES = {
    "my-first-growing-cycle": "07 我的种植法/我的用法｜测土、堆肥和种一茬.md",
    "my-compost-methods": "07 我的种植法/我的堆肥方法手册.md",
}


class Command(BaseCommand):
    help = "Copy reviewed gardening Markdown guides from the local vault into SQLite."

    def add_arguments(self, parser):
        parser.add_argument("vault", type=Path)

    @transaction.atomic
    def handle(self, *args, **options):
        for key, relative_path in GUIDES.items():
            try:
                markdown = (options["vault"] / relative_path).read_text(encoding="utf-8")
            except (OSError, UnicodeError) as error:
                raise CommandError(f"无法读取 {relative_path}：{error}") from error
            heading = markdown.splitlines()[0] if markdown else ""
            if not heading.startswith("# "):
                raise CommandError(f"缺少一级标题：{relative_path}")
            GardeningGuide.objects.update_or_create(key=key, defaults={
                "title": heading.removeprefix("# "),
                "markdown": markdown,
                "vault_path": relative_path,
            })
        self.stdout.write(f"已保存 {len(GUIDES)} 篇园艺指南。")
