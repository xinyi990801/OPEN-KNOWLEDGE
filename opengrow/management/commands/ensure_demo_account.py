from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "创建或重置评审演示账号（正式用户，不是临时访客）。"

    def handle(self, *args, **options):
        User = get_user_model()
        user, _ = User.objects.get_or_create(username="demo", defaults={"email": "demo@opengrow.local"})
        user.set_password("OpenGrow2026")
        user.is_active = True
        user.save(update_fields=["password", "is_active"])
        self.stdout.write("演示账号已就绪：demo / OpenGrow2026")
