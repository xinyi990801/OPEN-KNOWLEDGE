import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import GeoDataset


class Command(BaseCommand):
    help = "Register candidate geographic datasets without fetching data or activating integrations."

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "geo-datasets.json"
        count = 0
        for record in json.loads(path.read_text(encoding="utf-8")):
            key = record.pop("key")
            candidate = GeoDataset(key=key, **record)
            candidate.full_clean(validate_unique=False)
            _, created = GeoDataset.objects.get_or_create(key=key, defaults=record)
            count += created
        self.stdout.write(f"{count} candidate dataset entries added")
