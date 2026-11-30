from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("opengrow", "0022_gardeningguide"),
    ]

    operations = [
        migrations.AddField(
            model_name="balconywindow",
            name="source_note",
            field=models.CharField(blank=True, default="", max_length=300),
        ),
        migrations.AddField(
            model_name="balconywindow",
            name="source_url",
            field=models.URLField(blank=True, default="", max_length=500),
        ),
    ]
