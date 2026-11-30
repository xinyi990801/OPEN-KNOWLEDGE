"""Save every knowledge source used by the app into KnowledgeBlock and a JSON export."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.core.serializers.json import DjangoJSONEncoder

from opengrow.balcony import COMMON_FLOWERS, COMMON_VEGETABLES
from opengrow.compost_guides import METHODS
from opengrow.compost_recipe import VISUALS
from opengrow.knowledge_topics import TOPICS
from opengrow.method_variants import VARIANT_DATA
from opengrow.models import Crop, KnowledgeBlock, Protocol, Source
from opengrow.pest_content import PEST_GUIDE
from opengrow.plan_guides import BASE, CATEGORY_GROUP, OVERRIDES
from opengrow.views import garden_versions, public_latest


def _jsonable(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder, ensure_ascii=False))


class Command(BaseCommand):
    help = "Snapshot crops, protocols, sources, methods, compost, pest and guide content into the database."

    def add_arguments(self, parser):
        parser.add_argument("--output", default=str(settings.BASE_DIR / "submission" / "knowledge-content.json"))

        parser.add_argument("--page-output", type=Path)

    def handle(self, *args, **options):
        garden_ids = set(garden_versions().values_list("protocol_id", flat=True))
        source_protocol_ids = public_latest().filter(
            protocol__method_id="scientific",
        ).values("protocol_id")
        protocols = Protocol.objects.filter(pk__in=source_protocol_ids).select_related("crop", "method")

        blocks = [
            ("crops", "作物目录", {"crops": list(Crop.objects.values(
                "pk", "name", "category", "aliases", "botanical", "description", "priority"))},
             "Crop model"),
            ("protocols", "科证法协议与版本", {"protocols": [
                {"key": str(p.pk), "title": f"{p.crop.name} · {p.method.label}", "crop": p.crop_id,
                 "method": p.method_id,
                 "visibility": p.visibility, "scene": p.scene,
                 "garden_visible": p.pk in garden_ids,
                 "versions": [{"number": v.number, "document": v.document} for v in p.versions.filter(document__licensing__visibility__in=["public", "preview"])]}
                for p in protocols
            ]}, "Protocol / Version"),
            ("sources", "资料来源", {"sources": list(Source.objects.values(
                "pk", "title", "kind", "scene", "publisher", "authors", "url", "publication_date",
                "standard_number", "doi", "region", "license", "access", "standard_status", "notes"))},
             "Source model"),
            ("methods", "种法变体", {"common_vegetables": sorted(COMMON_VEGETABLES),
                                      "common_flowers": sorted(COMMON_FLOWERS),
                                      "variants": VARIANT_DATA}, "opengrow/method_variants.py"),
            ("compost", "堆肥方法、比例与时间轴",
             {"methods": METHODS, "visuals": VISUALS}, "opengrow/compost_guides.py / compost_recipe.py"),
            ("pest", "病虫害：生物与自制防治", PEST_GUIDE, "opengrow/pest_content.py"),
            ("guides", "种植步骤与品类指南",
             {"category_group": CATEGORY_GROUP, "base": BASE, "overrides": OVERRIDES},
             "opengrow/plan_guides.py"),
        ]
        blocks += [(f"topic-{key}", topic["title"], topic, "opengrow/knowledge_topics.py + web sources")
                   for key, topic in TOPICS.items()]
        count = 0
        for slug, title, payload, source in blocks:
            kind = "topics" if slug.startswith("topic-") else slug
            KnowledgeBlock.objects.update_or_create(
                slug=slug, defaults={"kind": kind, "title": title,
                                     "payload": _jsonable(payload), "source": source})
            count += 1
        snapshot = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "note": "知耕 OpenGrow 知识内容快照。协议含历史资料；garden_visible 为 true 的协议才进入当前园艺列表。",
            "blocks": [
                {"slug": block.slug, "kind": block.kind, "title": block.title,
                 "source": block.source, "payload": block.payload}
                for block in KnowledgeBlock.objects.filter(slug__in=[row[0] for row in blocks])
            ],
        }
        output = Path(options["output"])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
        # A compact human-facing copy for an external editor. Protocol documents stay out.
        page_copy = {
            "generated_at": snapshot["generated_at"],
            "note": "页面文案与规则快照：用于让外部工具简化文案/结构，不含协议原文。",
            "blocks": [block for block in snapshot["blocks"] if block["slug"] in
                       {"crops", "methods", "compost", "pest", "guides"} or block["kind"] == "topics"],
        }
        page_output = options["page_output"] or output.with_name("knowledge-page-copy.json")
        page_output.parent.mkdir(parents=True, exist_ok=True)
        page_output.write_text(json.dumps(page_copy, ensure_ascii=False, indent=1), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(
            f"Saved {count} knowledge blocks; full export {output.stat().st_size:,} bytes; "
            f"page copy {page_output.name} {page_output.stat().st_size:,} bytes."))
