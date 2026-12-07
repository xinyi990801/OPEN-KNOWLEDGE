"""Create/refresh the private operator account used to read public-beta stats."""
from __future__ import annotations

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "创建用于公测运营统计的内部账号（不在公开页面出现）。"

    def add_arguments(self, parser):
        parser.add_argument("--password", default=os.getenv("OPENGROW_OPS_PASSWORD", ""))

    def handle(self, *args, **options):
        User = get_user_model()
        password = (options.get("password") or "").strip()
        user, created = User.objects.get_or_create(
            username="beta-ops", defaults={"email": "ops@opengrow.local"})
        if created and not password:
            raise CommandError("首次创建运营账号必须提供 --password 或 OPENGROW_OPS_PASSWORD")
        user.is_staff = False
        user.is_superuser = False
        user.is_active = True
        if password:
            user.set_password(password)
        user.groups.clear()
        user.save()
        permission = Permission.objects.get(codename="view_ops_stats")
        user.user_permissions.set([permission])
        # The old shared review account must not remain a usable public login.
        demo = User.objects.filter(username="demo").first()
        if demo and not demo.is_staff:
            demo.is_active = False
            demo.set_unusable_password()
            demo.save(update_fields=["is_active", "password"])
        self.stdout.write(("创建" if created else "更新") + "内部运营账号：beta-ops")
