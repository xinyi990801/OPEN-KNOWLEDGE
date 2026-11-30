from __future__ import annotations

import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop, Method, Protocol, Source
from opengrow.protocols import empty_document, save_version


class Command(BaseCommand):
    help = "导入人工核对过的补充法批次；只为有明确来源的作物创建。"

    def add_arguments(self, parser):
        parser.add_argument("--file", default="data/supplement-verified-batch1.json")

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(settings.BASE_DIR) / options["file"]
        rows = json.loads(path.read_text(encoding="utf-8"))
        method = Method.objects.get(pk="supplement")
        created = skipped = 0
        for row in rows:
            crop = Crop.objects.get(pk=row["crop"])
            if Protocol.objects.filter(crop=crop, method=method, visibility="public").exists():
                skipped += 1
                continue
            url = row["source_url"]
            src, _ = Source.objects.get_or_create(
                url=url,
                defaults={
                    "key": "ext-" + hashlib.sha1(url.encode()).hexdigest()[:16],
                    "title": row["source_title"][:255], "kind": "practice",
                    "scene": Source.Scene.BALCONY, "region": row.get("region", "")[:120],
                    "publisher": row.get("publisher", ""), "license": "待核实",
                    "access": "public", "notes": row.get("summary", "")[:1000],
                },
            )
            doc = empty_document()
            doc["protocol_title"] = f"{row['name']} · 补充法（公开资料整理）"[:255]
            doc["region"].update(country="中国", regional_description=row.get("region", "") + "；具体以当地品种和天气为准。")
            doc["timing"].update(seasonal_conditions=row.get("summary", "")[:1000])
            doc["cultivation"].update(cultivation_type="阳台盆/槽或小院地栽，按实际条件", balcony=True)
            doc["planting"]["sowing_method"] = row.get("planting", "")
            doc["management"]["irrigation_requirements"] = row.get("care", "")
            doc["harvest"]["maturity_indicators"] = row.get("harvest", "")
            doc["verification"].update(
                verification_status="unverified", evidence_type="practice", review_status="community",
                limitations="按公开 Extension/大学推广资料整理；不同品种和地区仍需核对，不替代当地农技建议。",
                safety_notes="入口作物只用成熟、来源清楚的堆肥；不明污染土与未登记农药不要使用。",
            )
            doc["licensing"].update(
                visibility="public", license_type="公开资料摘要（授权待核实）",
                redistribution_allowed=False, modification_allowed=False,
                attribution_required=True, commercial_use_allowed=False,
            )
            doc["steps"] = [{"title": f"步骤 {i+1}", "instructions": text} for i, text in enumerate(row.get("steps", []))]
            evidence = [
                (src, "planting.sowing_method", "Extension 资料", "人工核对后摘要"),
                (src, "management.irrigation_requirements", "Extension 资料", "人工核对后摘要"),
                (src, "harvest.maturity_indicators", "Extension 资料", "人工核对后摘要"),
                (src, "steps", "Extension 资料", "人工核对后摘要"),
            ]
            protocol = Protocol.objects.create(crop=crop, method=method, visibility="public", scene=Protocol.Scene.BALCONY)
            save_version(protocol, doc, evidence=evidence, change="补充法来源核验批次 1")
            created += 1
        self.stdout.write(f"来源核验补充法：新增 {created}，跳过 {skipped}")
