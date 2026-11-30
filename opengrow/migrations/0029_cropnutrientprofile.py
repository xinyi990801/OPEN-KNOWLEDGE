from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("opengrow", "0028_communitymethod")]
    operations = [
        migrations.CreateModel(
            name="CropNutrientProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("elements", models.JSONField(default=list)),
                ("note", models.TextField(blank=True)),
                ("basis", models.TextField(blank=True)),
                ("sources", models.JSONField(blank=True, default=list)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("crop", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="nutrient_profile", to="opengrow.crop")),
            ],
        ),
    ]
