from __future__ import annotations

import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from opengrow.models import Crop, Method, Protocol, Source, Version
from opengrow.protocols import empty_document, save_version


def source_key(url: str) -> str:
    return "prod-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


class Command(BaseCommand):
    help = "只为已有公开来源的作物生成『补充法』；没有来源的作物不伪造。"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="删除旧补充法后重建（仅限本项目生成的公开补充法）")

    @transaction.atomic
    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR) / "data"
        production = json.loads((root / "crop-production.json").read_text(encoding="utf-8"))
        if options["reset"]:
            Version.objects.filter(protocol__method_id="supplement", protocol__owner__isnull=True).delete()
            deleted, _ = Protocol.objects.filter(method_id="supplement", owner__isnull=True).delete()
            self.stdout.write(f"已清理旧补充法对象：{deleted}")
        method = Method.objects.get(pk="supplement")
        created = skipped = 0
        for crop in Crop.objects.order_by("pk"):
            prod = production.get(crop.pk)
            if not prod:
                continue
            if Protocol.objects.filter(crop=crop, method=method, visibility="public").exists():
                skipped += 1
                continue
            doc = empty_document()
            doc["protocol_title"] = f"{crop.name} · 补充法（公开资料整理）"[:255]
            doc["region"].update(country="中国", regional_description="按公开资料整理；具体地区、品种和当年天气仍需核对。")
            doc["timing"].update(seasonal_conditions="按公开资料与当地气候核对；没有统一播期。")
            doc["cultivation"].update(cultivation_type="阳台盆/槽或小院地栽，按实际条件", balcony=True)
            doc["planting"]["sowing_method"] = prod.get("planting") or "按种子包装和当地农技指导播种。"
            doc["management"]["fertilization_plan"] = prod.get("care") or "按实际长势管理水肥与病虫。"
            doc["harvest"]["maturity_indicators"] = prod.get("harvest") or "按品种成熟度分批采收。"
            doc["verification"].update(
                verification_status="unverified", evidence_type="practice", review_status="community",
                limitations="按作物档案已整理的公开资料生成；未逐条复核，不替代当地农技或农药登记建议。",
                safety_notes="入口作物只用成熟、来源清楚的堆肥；不明污染土与未登记农药不要使用。",
            )
            doc["licensing"].update(
                visibility="public", license_type="公开资料整理（授权待核实）", redistribution_allowed=True,
                modification_allowed=True, attribution_required=True, commercial_use_allowed=False,
            )
            doc["steps"] = [
                {"title": "播栽", "instructions": prod.get("planting") or "按品种说明播种或定植。"},
                {"title": "管理", "instructions": prod.get("care") or "按长势管理水肥与病虫。"},
                {"title": "采收", "instructions": prod.get("harvest") or "按成熟度分批采收。"},
                {"title": "观察", "instructions": prod.get("observe") or "记录长势、病虫和采收结果。"},
            ]
            sources = []
            for item in (prod.get("sources") or [])[:2]:
                url = (item.get("url") or "").strip()
                title = (item.get("title") or "").strip()
                if not url or not title:
                    continue
                src, _ = Source.objects.get_or_create(
                    url=url,
                    defaults={
                        "key": source_key(url), "title": title[:255], "kind": "practice",
                        "scene": Source.Scene.BALCONY, "region": "中国", "license": "待核实",
                        "access": "public", "notes": item.get("scope", "")[:1000],
                    },
                )
                sources.append(src)
            evidence = []
            for src in sources:
                evidence.extend([
                    (src, "planting.sowing_method", "作物档案 · 播栽", "项目已整理的公开资料"),
                    (src, "management.fertilization_plan", "作物档案 · 管理", "项目已整理的公开资料"),
                    (src, "harvest.maturity_indicators", "作物档案 · 采收", "项目已整理的公开资料"),
                    (src, "steps", "作物档案 · 步骤", "项目已整理的公开资料"),
                ])
            protocol = Protocol.objects.create(crop=crop, method=method, visibility="public", scene=Protocol.Scene.BALCONY)
            save_version(protocol, doc, evidence=evidence, change="按公开资料补齐补充法")
            created += 1
        self.stdout.write(f"有来源的补充法：新增 {created}，跳过 {skipped}；无来源作物保持空白")
