from django.db import migrations


def downgrade_beta_ops(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")
    user = User.objects.filter(username="beta-ops").first()
    if not user:
        return
    permission = Permission.objects.filter(codename="view_ops_stats").first()
    if permission is None:
        content_type = ContentType.objects.filter(app_label="opengrow", model="analyticsevent").first()
        if content_type:
            permission = Permission.objects.create(
                codename="view_ops_stats",
                name="Can view public beta operations statistics",
                content_type=content_type,
            )
        else:
            # The permission/content type will be created by post_migrate.
            # Never clear the account's access without being able to grant it.
            return
    user.is_staff = False
    user.is_superuser = False
    user.save(update_fields=["is_staff", "is_superuser"])
    user.groups.clear()
    user.user_permissions.set([permission] if permission else [])


class Migration(migrations.Migration):
    dependencies = [("opengrow", "0036_gardendiary_plan_snapshot")]
    operations = [migrations.RunPython(downgrade_beta_ops, migrations.RunPython.noop)]
