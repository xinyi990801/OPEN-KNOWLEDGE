from __future__ import annotations

import hashlib, json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop, Method, Protocol, Source
from opengrow.protocols import empty_document, save_version


class Command(BaseCommand):
    help = "导入 Plants For A Future 物种页的栽培摘录；只为有页面来源的作物。"

    def add_arguments(self, parser):
        parser.add_argument("--file", default="data/pfaf-supplements.json")

    @transaction.atomic
    def handle(self, *args, **options):
        rows = json.loads((Path(settings.BASE_DIR) / options["file"]).read_text(encoding="utf-8"))
        method = Method.objects.get(pk="supplement")
        created = skipped = 0
        for row in rows:
            crop = Crop.objects.filter(pk=row["crop"]).first()
            if not crop: continue
            if Protocol.objects.filter(crop=crop, method=method, visibility="public").exists():
                skipped += 1; continue
            url = row["source_url"]
            src, _ = Source.objects.get_or_create(url=url, defaults={
                "key": "pfaf-" + hashlib.sha1(url.encode()).hexdigest()[:16],
                "title": row["source_title"][:255], "kind": "practice",
                "scene": Source.Scene.BALCONY, "region": "温带/亚热带参考", "license": "待核实",
                "access": "public", "notes": "Plants For A Future 物种页栽培段摘录，需按本地条件复核。",
            })
            doc = empty_document()
            doc["protocol_title"] = f"{row['name']} · 补充法（PFAF 栽培摘录）"[:255]
            doc["region"].update(country="中国", regional_description="从 Plants For A Future 物种页栽培段摘录；具体以本地品种和气候为准。")
            doc["timing"].update(seasonal_conditions=row.get("summary", "")[:1200])
            doc["cultivation"].update(cultivation_type="阳台盆/槽或小院地栽，按实际条件", balcony=True)
            doc["planting"]["sowing_method"] = row.get("planting") or row.get("summary", "")[:800]
            doc["management"]["irrigation_requirements"] = row.get("care") or "按来源页的土壤/水分要求管理。"
            doc["harvest"]["maturity_indicators"] = row.get("harvest") or "按来源页和实际成熟度判断。"
            doc["verification"].update(
                verification_status="unverified", evidence_type="practice", review_status="community",
                limitations="从 PFAF 物种页自动摘录，未逐条人工复核；不同品种/地区需核对，不替代当地农技。",
                safety_notes="入口作物只用成熟、来源清楚的堆肥；不明污染土与未登记农药不要使用。",
            )
            doc["licensing"].update(visibility="public", license_type="公开资料摘录（授权待核实）",
                                    redistribution_allowed=False, modification_allowed=False,
                                    attribution_required=True, commercial_use_allowed=False)
            steps = row.get("steps") or [row.get("summary", "按来源页栽培说明。")]
            doc["steps"] = [{"title": f"来源页要点 {i+1}", "instructions": s[:500]} for i, s in enumerate(steps[:4])]
            evidence = [
                (src, "planting.sowing_method", "PFAF Cultivation details", "自动摘录，待复核"),
                (src, "management.irrigation_requirements", "PFAF Cultivation details", "自动摘录，待复核"),
                (src, "harvest.maturity_indicators", "PFAF Cultivation details", "自动摘录，待复核"),
                (src, "steps", "PFAF Cultivation details", "自动摘录，待复核"),
            ]
            protocol = Protocol.objects.create(crop=crop, method=method, visibility="public", scene=Protocol.Scene.BALCONY)
            save_version(protocol, doc, evidence=evidence, change="PFAF 物种页摘录批次")
            created += 1
        self.stdout.write(f"PFAF 来源补充法：新增 {created}，跳过 {skipped}")
