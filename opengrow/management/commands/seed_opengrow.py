import json
from copy import deepcopy

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.crop_catalogs import gardening_scope
from opengrow.models import Crop, Method, Protocol, Source
from opengrow.protocols import empty_document, save_version

DEMO_IDS = ("4da21672-d886-41ca-94bc-52a41567fde1", "a9bdb18d-a877-4a8d-9aef-050bb2cd3214")


def span(lo, hi, unit, conditions):
    return dict(original_value=f"{lo}～{hi}", original_unit=unit, standard_value=None, standard_unit=unit,
                min=lo, max=hi, conditions=conditions, notes=None)


def window(months, description, conditions):
    return dict(start_date=None, end_date=None, months=months, description=description, conditions=conditions)


class Command(BaseCommand):
    help = "Bootstrap the beginner gardening catalog and its example protocol."

    def add_arguments(self, parser):
        parser.add_argument("--include-field", action="store_true", help="Include historical field demonstration data.")

    @transaction.atomic
    def handle(self, *args, **options):
        scope = gardening_scope()
        include_field = options["include_field"]
        root = settings.BASE_DIR / "data"
        for name, model in [("crops", Crop), ("sources", Source)]:
            rows = json.loads((root / f"{name}.json").read_text())
            if name == "sources":
                rows.extend(json.loads((root / "sources-balcony-herb.json").read_text()))
            for row in rows:
                key = row.pop("key")
                if include_field or key in scope[name]:
                    if name == "sources":
                        row["scene"] = Source.Scene.BALCONY if key in scope[name] else Source.Scene.FIELD
                    if name != "sources" or not Source.objects.exclude(pk=key).filter(url=row["url"]).exists():
                        model.objects.get_or_create(key=key, defaults=row)
        for order, (key, label, description) in enumerate((
            ("scientific", "科证法", "循着技术指导、标准与科研资料查找依据。"),
            ("personal", "自种法", "按自己的地块条件和种植方案，记录并持续修订。"),
            ("supplement", "补充法", "社区成员发布自己的种植方法、经验和补充依据。"),
        ), 1):
            Method.objects.get_or_create(key=key, defaults=dict(label=label, description=description, order=order))
        if not include_field:
            document = json.loads((root / "import_protocols" / "mint-balcony.json").read_text())
            protocol, _ = Protocol.objects.get_or_create(pk=document["protocol_id"], defaults={
                "crop_id": document["crop_id"], "method_id": document["method_type"], "visibility": "preview",
            })
            if not protocol.versions.exists():
                evidence = [
                    (Source.objects.get(pk=row["source_id"]), row["field_path"], row["section_reference"],
                     row["evidence_record"] or "") for row in document["sources"]
                ]
                save_version(protocol, document, evidence=evidence, change="园艺入门薄荷协议样本")
            self.stdout.write(f"{Crop.objects.count()} crops, {Source.objects.count()} sources")
            return
        source = Source.objects.get(pk="beijing-lettuce")
        doc = empty_document()
        doc["region"].update(country="中国", province="北京市", city="北京市")
        doc["timing"]["seasonal_conditions"] = "秋茬"
        doc["cultivation"].update(cultivation_type="露地秋茬", open_field=True)
        doc["planting"].update(
            sowing_depth=span(0.5, 0.8, "cm", "自行穴盘育苗的压穴深度"),
            plant_spacing=span(28, 33, "cm", "单垄双行交错定植"),
            row_spacing=span(30, 35, "cm", "单垄双行交错定植"),
            bed_width=span(45, 50, "cm", "机械起垄的垄面"),
            bed_height=span(15, 20, "cm", "机械起垄"),
        )
        doc["harvest"]["maturity_indicators"] = "看叶球松紧，轻按球顶时能感到适度阻力即可采收。"
        doc["verification"].update(review_status="pending", verification_status="unverified",
                                   evidence_type="guidance", limitations="仅整理京郊露地秋茬结球生菜的部分技术事实。")
        doc["licensing"].update(license_type="项目结构化事实摘要，原文授权待核实",
                                modification_allowed=True, attribution_required=True)
        doc["steps"] = [
            dict(title="播种育苗", instructions="自行穴盘育苗时依播种深度压穴。"),
            dict(title="整地和定植", instructions="整地起垄后，在单垄上交错定植两行。"),
            dict(title="判断采收", instructions="检查叶球的紧实程度，适时采收。"),
        ]
        facts = [
            ("cultivation.open_field", "导语", "针对京郊露地秋茬结球生菜。"),
            ("cultivation.cultivation_type", "导语", "指导范围为露地秋茬结球生菜。"),
            ("timing.seasonal_conditions", "二、茬口安排", "按平原与山区安排不同的秋茬农时。"),
            ("planting.sowing_depth", "三、播种育苗", "数值适用于自行穴盘育苗。"),
            ("planting.bed_width", "四、整地做畦", "机械起垄的垄面。"),
            ("planting.bed_height", "四、整地做畦", "机械起垄的垄高。"),
            ("planting.row_spacing", "五、定植", "在交错排列的两行之间量取。"),
            ("planting.plant_spacing", "五、定植", "在同一行的相邻植株之间量取。"),
            ("harvest.maturity_indicators", "七、适时采收", "按叶球紧实程度判断。"),
            ("steps", "三、播种育苗；四、整地做畦；五、定植；七、适时采收", "按原文步骤整理。"),
        ]
        for index, (area, sow, plant, harvest, months) in enumerate((
            ("中南部平原", "7月中旬左右", "8月中旬左右", "10月中旬左右", [10]),
            ("北部山区", "7月上旬", "8月上旬", "9月底至10月上旬", [9, 10]),
        )):
            content = deepcopy(doc)
            content["protocol_title"] = f"京郊{area} · 露地秋茬结球生菜"
            content["region"]["regional_description"] = "顺义、大兴、通州等" if index == 0 else "延庆、怀柔等"
            content["timing"].update(sowing_window=window([7], sow, area),
                                     transplanting_window=window([8], plant, area),
                                     harvest_window=window(months, harvest, area))
            protocol, _ = Protocol.objects.get_or_create(id=DEMO_IDS[index], defaults={
                "crop_id": "lettuce", "method_id": "scientific", "visibility": "preview", "scene": Protocol.Scene.FIELD,
                "parent": None if index == 0 else base,
            })
            if not protocol.versions.exists():
                evidence = facts + [(field, "二、茬口安排", area) for field in (
                    "timing.sowing_window", "timing.transplanting_window", "timing.harvest_window",
                    "region.regional_description", "region.city", "region.province", "region.country")]
                save_version(protocol, content, evidence=[(source, *item) for item in evidence], change="来源样本初次整理")
            if index == 0:
                base = protocol.versions.get(number=1)
        self.stdout.write(f"{Crop.objects.count()} crops, {Source.objects.count()} sources, 2 source-backed samples")

