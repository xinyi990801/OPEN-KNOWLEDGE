from django.db import migrations


def downgrade_beta_ops(apps, schema_editor):
    User = apps.get_model("auth", "User")
    Permission = apps.get_model("auth", "Permission")
    user = User.objects.filter(username="beta-ops").first()
    if not user:
        return
    permission = Permission.objects.filter(codename="view_ops_stats").first()
    user.is_staff = False
    user.is_superuser = False
    user.is_active = True
    user.save(update_fields=["is_staff", "is_superuser", "is_active"])
    user.groups.clear()
    user.user_permissions.set([permission] if permission else [])


class Migration(migrations.Migration):
    dependencies = [("opengrow", "0036_gardendiary_plan_snapshot")]
    operations = [migrations.RunPython(downgrade_beta_ops, migrations.RunPython.noop)]
