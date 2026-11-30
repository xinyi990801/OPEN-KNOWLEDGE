import json

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import LearningActivity


class Command(BaseCommand):
    help = "Initialize starter activities for home growers, students, and field trips."

    @transaction.atomic
    def handle(self, *args, **options):
        path = settings.BASE_DIR / "data" / "learning-activities.json"
        for row in json.loads(path.read_text(encoding="utf-8")):
            activity, created = LearningActivity.objects.get_or_create(key=row.pop("key"), defaults=row)
            if created:
                activity.full_clean()
        self.stdout.write(f"{LearningActivity.objects.count()} learning activities")
