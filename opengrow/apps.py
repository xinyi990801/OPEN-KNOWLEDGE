from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _sqlite_pragmas(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.execute("PRAGMA synchronous=NORMAL;")


class OpenGrowConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "opengrow"
    verbose_name = "知耕 OpenGrow"

    def ready(self):
        connection_created.connect(_sqlite_pragmas, dispatch_uid="opengrow_sqlite_pragmas")
