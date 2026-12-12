"""Create a consistent SQLite backup and remove backups older than N days."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "备份 SQLite 数据库到 backups/（默认保留 14 天）。"

    def add_arguments(self, parser):
        parser.add_argument("--keep-days", type=int, default=14)

    def handle(self, *args, **options):
        db_path = Path(settings.DATABASES["default"]["NAME"])
        if not db_path.exists():
            raise CommandError(f"数据库不存在：{db_path}")
        target_dir = Path(settings.BASE_DIR) / "backups"
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = target_dir / f"opengrow-{stamp}.sqlite3"
        source = sqlite3.connect(str(db_path))
        dest = sqlite3.connect(str(target))
        try:
            source.backup(dest)
        finally:
            dest.close()
            source.close()
        try:
            check = sqlite3.connect(str(target))
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
            tables = check.execute("SELECT count(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
            check.close()
        except sqlite3.DatabaseError as error:
            target.unlink(missing_ok=True)
            raise CommandError(f"备份校验失败：{error}") from error
        if integrity != "ok" or tables < 5:
            target.unlink(missing_ok=True)
            raise CommandError(f"备份校验失败：integrity={integrity}, tables={tables}")
        keep = max(1, int(options["keep_days"]))
        cutoff = datetime.now() - timedelta(days=keep)
        for old in target_dir.glob("opengrow-*.sqlite3"):
            if datetime.fromtimestamp(old.stat().st_mtime) < cutoff:
                old.unlink(missing_ok=True)
        self.stdout.write(f"备份完成并通过校验：{target} ({tables} tables)")
