from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Fail fast before migrations if the update shell is pointed at the wrong database."

    def add_arguments(self, parser):
        parser.add_argument("--require-sqlite", required=True)

    def handle(self, *args, **options):
        cfg = settings.DATABASES["default"]
        expected = Path(options["require_sqlite"]).resolve()
        if cfg["ENGINE"] != "django.db.backends.sqlite3":
            raise CommandError(f"expected SQLite, got {cfg['ENGINE']}")
        actual = Path(cfg["NAME"]).resolve()
        if actual != expected:
            raise CommandError(f"wrong SQLite target\n expected: {expected}\n actual:   {actual}")
        self.stdout.write(f"DB target OK: {actual}")
