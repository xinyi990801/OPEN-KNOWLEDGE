from django.db import migrations


def forwards(apps, schema_editor):
    Method = apps.get_model("opengrow", "Method")
    Method.objects.filter(pk="customary").delete()
    Method.objects.filter(pk="scientific").update(order=1)
    Method.objects.filter(pk="personal").update(
        order=2, label="自种法", description="按自己的地块条件和种植方案，记录并持续修订。"
    )
    Method.objects.filter(pk="supplement").update(
        order=3, description="社区成员发布自己的种植方法、经验和补充依据。"
    )


class Migration(migrations.Migration):
    dependencies = [("opengrow", "0026_growingcycle_soil_pretreatment_and_more")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
