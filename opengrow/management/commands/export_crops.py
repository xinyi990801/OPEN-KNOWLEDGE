"""从应用数据库把作物同步到 Obsidian 知识库（增量，只补不覆盖）。

职责边界：
- 已有作物 md：仅当 botanical / description 为空时，从应用补值；其余内容（family、
  genus、协议链接、三法入口、原文依据等手工字段）一律不动。
- 缺失作物 md：按统一模板生成占位档案（frontmatter + 基础结构）。
- 缺失分类目录：自动创建。

用法：
    uv run python manage.py export_crops [知识库目录] [--apply] [--report 报告路径]

不加 --apply 时只预览，不写文件。
"""
from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from opengrow.models import Crop

DEFAULT_VAULT = Path("/Users/linyi/Desktop/知耕/知耕")
CROP_DIR = "03 作物"


def frontmatter(crop: Crop) -> str:
    aliases = crop.aliases or []
    alias_yaml = "\n".join(f"- {a}" for a in aliases)
    lines = [
        "---",
        "type: crop",
        f"id: {crop.key}",
        f"name: {crop.name}",
        f"category: {crop.category}",
    ]
    if alias_yaml:
        lines.append("aliases:")
        lines.append(alias_yaml)
    else:
        lines.append("aliases: []")
    lines += [
        f"botanical: {crop.botanical}",
        f"description: {crop.description}",
        f"priority: {'true' if crop.priority else 'false'}",
        "---",
        "",
    ]
    return "\n".join(lines)


def placeholder_body(crop: Crop) -> str:
    botanical = crop.botanical or ""
    aliases = "、".join(crop.aliases or [])
    alias_line = f"\n\n**别名**　{aliases}" if aliases else ""
    desc = crop.description or "此作物暂无描述。"
    return (
        f"# {crop.name}\n\n"
        f"**作物分类**　{crop.category}\n"
        f"{alias_line}\n"
        f"**代表学名**　*{botanical}*\n\n"
        f"{desc}\n\n"
        f"## 三种种植法\n\n"
        f"- **科证法｜资料整理**　先读原文依据，再选相符的露地或设施条件。数值参数待按地区和品种提取成协议。\n"
        f"- **自种法｜我的种植方式**　我先在自己的地块按流程做小批试种，记录播期、长势与采收。\n"
        f"- **补充法｜拟收集**　对比播期、品种或管理方法，提交日期、适用条件、实测数据和原文定位。\n\n"
        f"### 三法入口\n\n"
        f"| 方法 | 本作物记录 | 入口 |\n"
        f"| --- | --- | --- |\n"
                f"| 科证法 | 0 份 | [[00 数据库/协议目录\\|协议目录]] · [[02 协议/方法模板/科证法模板\\|科证法模板]] |\n"
        f"| 自种法 | — | [[07 我的种植法/我的种植法目录\\|在种植法目录新建草稿]] |\n"
        f"| 补充法 | 0 份 | [[02 协议/补充法/补充法目录\\|补充法目录]] · [[05 技术/四种种植方法接口#六、补充法与合作人\\|提交机制]] |\n\n"
        f"## 原文依据\n\n"
        f"- 待补充来源。\n"
    )


def patch_frontmatter(text: str, crop: Crop) -> tuple[str, bool]:
    """把空白的 botanical/description 补上。返回 (新文本, 是否修改)。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text, False
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in {"---", "..."}), None)
    if end is None:
        return text, False
    changed = False
    head = lines[:end + 1]
    body = lines[end + 1:]
    new_head = []
    for line in head:
        stripped = line.strip()
        if stripped.startswith("botanical:") and (stripped.endswith("''") or stripped.endswith('""') or stripped == "botanical:"):
            new_head.append(f"botanical: {crop.botanical}")
            changed = True
        elif stripped.startswith("description:") and (stripped.endswith("''") or stripped.endswith('""') or stripped == "description:"):
            new_head.append(f"description: {crop.description}")
            changed = True
        else:
            new_head.append(line)
    if not changed:
        return text, False
    return "\n".join(new_head) + "\n" + "\n".join(body), True


class Command(BaseCommand):
    help = "把应用作物同步到 Obsidian 知识库（增量，只补不覆盖）。"

    def add_arguments(self, parser):
        parser.add_argument("vault", nargs="?", type=Path, default=DEFAULT_VAULT)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--report", type=Path)

    def handle(self, *args, **options):
        vault: Path = options["vault"]
        crop_dir = vault / CROP_DIR
        if not crop_dir.exists():
            raise CommandError(f"找不到作物目录 {crop_dir}")
        if options["report"] and options["report"].exists():
            raise CommandError("请选择一个尚不存在的报告路径。")

        crops = list(Crop.objects.order_by("category", "name"))
        report = {"updated": [], "created": [], "missing_dir": [], "skipped": []}

        for crop in crops:
            target_dir = crop_dir / crop.category
            target = target_dir / f"{crop.name}.md"
            if target.exists():
                text = target.read_text(encoding="utf-8-sig")
                new_text, changed = patch_frontmatter(text, crop)
                if changed:
                    if options["apply"]:
                        target.write_text(new_text, encoding="utf-8")
                    report["updated"].append(str(target.relative_to(vault)))
                else:
                    report["skipped"].append(str(target.relative_to(vault)))
            else:
                if not target_dir.exists():
                    report["missing_dir"].append(crop.category)
                if options["apply"]:
                    target_dir.mkdir(parents=True, exist_ok=True)
                    target.write_text(frontmatter(crop) + placeholder_body(crop), encoding="utf-8")
                report["created"].append(str(target.relative_to(vault)))

        summary = {
            "updated": len(report["updated"]),
            "created": len(report["created"]),
            "missing_dirs": sorted(set(report["missing_dir"])),
            "skipped_unchanged": len(report["skipped"]),
        }
        self.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2))
        if options["report"]:
            with options["report"].open("w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
