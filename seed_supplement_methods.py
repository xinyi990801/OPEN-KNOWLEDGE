from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop, Method, Protocol, Version
from opengrow.protocols import empty_document, save_version

GENERIC_STEPS = {
    "叶菜类": [
        ("先定场景", "只种几盆就选盆或槽；小院地栽先看排水、前茬和日照。不要直接套用别人的播期。"),
        ("选品种与播期", "看种子包装上的适温与当地农技/天气，先小批试种；不确定就晚一点播。"),
        ("播下并保持水分", "按包装深度播种，覆土薄、保持湿润但不积水；出苗后及时间苗。"),
        ("观察与记录", "记下出苗、叶片颜色、虫害和采收；失败也留下原因，下一茬再调整。"),
    ],
    "果菜类": [
        ("先定场景", "阳台选盆/槽，小院选一行或两行；确认日照、承重、排水和搭架空间。"),
        ("选品种与定植", "按当地气候选早/晚熟品种；霜险过后再定植，先炼苗。"),
        ("支架与水分", "按品种搭架、绑蔓或整枝；见干见湿，开花结果期避免忽干忽湿。"),
        ("观察与记录", "记录开花、坐果、裂果、病虫和实际采收；不要只看叶片判断产量。"),
    ],
    "根茎类": [
        ("先看土", "根茎类需要疏松、排水好的土；容器要深，地栽先翻松并去掉石块。"),
        ("选品种与播期", "按当地气候和品种说明决定播期；不要用过小的盆。"),
        ("间苗与水分", "出苗后间苗，保持均匀水分；根膨大期避免忽干忽湿。"),
        ("观察与记录", "记录根部大小、分叉、裂根和采收；下一茬换土或轮作。"),
    ],
}
DEFAULT_STEPS = [
    ("先确认条件", "按你所在地的气候、光照、空间和排水判断；不确定时先小规模试种。"),
    ("选品种与时间", "查看种子包装和当地农技资料，选择适合本地的品种与播期。"),
    ("种下并观察", "按说明播种或定植，保持适宜水分；出苗后记录长势和异常。"),
    ("留下记录", "记录实际做法、天气、病虫和结果；失败也保留，下一次再修正。"),
]


class Command(BaseCommand):
    help = "为每个作物补齐至少一份公开的『补充法』实践参考；不伪造科证法。"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get("dry_run"):
            self.stdout.write(f"将检查 {Crop.objects.count()} 个作物的补充法")
            return
        root = Path(settings.BASE_DIR) / "data"
        production = json.loads((root / "crop-production.json").read_text(encoding="utf-8"))
        created = skipped = 0
        for crop in Crop.objects.order_by("pk"):
            if Version.objects.filter(protocol__crop=crop, protocol__method_id="supplement").exists():
                skipped += 1
                continue
            doc = empty_document()
            prod = production.get(crop.pk) or {}
            category = crop.category or ""
            steps = GENERIC_STEPS.get(category, DEFAULT_STEPS)
            doc["protocol_title"] = f"{crop.name} · 社区补充种法（通用起点）"[:255]
            doc["region"].update(country="中国", regional_description="通用起点；请先按所在地区、品种和当年天气核对，不作为当地农时结论。")
            doc["timing"].update(seasonal_conditions="按当地气候与品种核对；没有统一播期。", timing_notes="先小批试种，记录实际出苗与长势。")
            doc["cultivation"].update(cultivation_type="阳台盆/槽或小院地栽，按实际条件", balcony=True, open_field=True)
            doc["planting"].update(sowing_method="按种子包装或当地农技指导播种；不确定时先育苗。")
            doc["management"].update(
                irrigation_requirements="见干见湿，容器和地栽都以排水为先；不要按固定天数机械浇水。",
                fertilization_plan="优先使用充分腐熟的堆肥，少量多次；未腐熟材料不直接接触根系。",
                pest_management="先隔离、清理病叶，再用物理/生物方法；自制喷液先小面积试用。",
                disease_management="通风、降湿、清理病残体；严重或持续不好转时求助当地农技。",
            )
            doc["harvest"].update(maturity_indicators="按品种说明和实际成熟度判断，不只看天数。", harvest_method="分批采收，先采成熟或过密部分。")
            if prod:
                doc["protocol_title"] = f"{crop.name} · 社区补充种法（公开资料整理）"[:255]
                doc["planting"]["sowing_method"] = prod.get("planting") or doc["planting"]["sowing_method"]
                doc["management"]["fertilization_plan"] = prod.get("care") or doc["management"]["fertilization_plan"]
                doc["harvest"]["maturity_indicators"] = prod.get("harvest") or doc["harvest"]["maturity_indicators"]
                steps = [
                    ("播栽", prod.get("planting") or "按品种说明播种或定植。"),
                    ("管理", prod.get("care") or "按实际长势管理水肥与病虫。"),
                    ("采收", prod.get("harvest") or "按成熟度分批采收。"),
                    ("观察", prod.get("observe") or "记录长势、病虫和采收结果。"),
                ]
            doc["verification"].update(
                verification_status="unverified", evidence_type="practice", review_status="community",
                limitations="社区补充：由公开种植资料与项目已整理内容综合，未逐条核验；不替代当地农技或农药登记建议。",
                safety_notes="入口作物只用成熟、来源清楚的堆肥；不明污染土、未登记农药与来源不明材料不要使用。",
            )
            doc["licensing"].update(
                visibility="public", license_type="社区整理（待核实）", redistribution_allowed=True,
                modification_allowed=True, attribution_required=True, commercial_use_allowed=False,
            )
            doc["steps"] = [{"title": title, "instructions": text} for title, text in steps]
            protocol = Protocol.objects.create(crop=crop, method=Method.objects.get(pk="supplement"), visibility="public", scene=Protocol.Scene.BALCONY)
            save_version(protocol, doc, change="补齐补充法通用实践参考")
            created += 1
        self.stdout.write(f"补充法：新增 {created}，跳过已有 {skipped}")
