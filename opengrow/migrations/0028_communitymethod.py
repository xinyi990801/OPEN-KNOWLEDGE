from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("opengrow", "0027_remove_customary_method"),
    ]
    operations = [
        migrations.CreateModel(
            name="CommunityMethod",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=120, verbose_name="方法标题")),
                ("summary", models.TextField(verbose_name="一句话说明")),
                ("region", models.CharField(blank=True, max_length=80, verbose_name="适用地区")),
                ("environment", models.CharField(blank=True, max_length=160, verbose_name="适用环境")),
                ("months", models.JSONField(blank=True, default=list, verbose_name="适用月份")),
                ("materials", models.TextField(blank=True, verbose_name="材料与准备")),
                ("steps", models.TextField(verbose_name="具体步骤")),
                ("risks", models.TextField(blank=True, verbose_name="风险与失败点")),
                ("source_note", models.TextField(blank=True, verbose_name="经验来源 / 依据")),
                ("visibility", models.CharField(choices=[("public", "公开"), ("preview", "仅登录可见"), ("private", "仅自己可见")], default="public", max_length=12)),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("author", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="community_methods", to=settings.AUTH_USER_MODEL)),
                ("crop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="community_methods", to="opengrow.crop")),
            ],
            options={"ordering": ["-updated", "-pk"]},
        ),
    ]
