"""知耕 OpenGrow 知识库复核脚本。

用途：把「协议是否合法、字段是否有证据、作物计数是否对得上、来源是否闭合、
模板是否能被导入器接受」这些检查固化成一条命令，交付一版就跑一遍。

用法：
    uv run python scripts/audit_vault.py [知识库目录] [--json 报告路径]

默认知识库目录为 /Users/linyi/Desktop/知耕/知耕。
退出码：0 全部通过；1 有问题（明细打印在标准输出）。
只读，不修改任何文件。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

BASE = Path(__file__).resolve().parent.parent
SCHEMA_PATH = BASE / "OGP.schema.json"
SEED_SOURCES = BASE / "data" / "sources.json"

# 这些模块不要求逐字段证据：来源/审核/授权/版本本身是元数据，
# 步骤与时间窗按父级证据覆盖（父级有证据即视为覆盖子键）。
EVIDENCE_EXEMPT = {
    "ogp_version", "protocol_id", "protocol_version", "protocol_title", "method_type",
    "crop_id", "variety_id", "author_id", "parent_protocol_id", "parent_version_id",
    "created_at", "updated_at", "region", "environment", "timing", "cultivation",
    "planting", "management", "harvest", "verification", "versioning", "licensing",
    "sources", "steps",
}


def read_frontmatter(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in {"---", "..."}), None)
    if end is None:
        return None
    try:
        return yaml.safe_load("\n".join(lines[1:end])) or {}
    except yaml.YAMLError:
        return None


def leaves(node, prefix=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from leaves(value, f"{prefix}.{key}" if prefix else key)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from leaves(value, f"{prefix}[{index}]")
    else:
        yield prefix, node


def exempt(path: str) -> bool:
    return any(path == key or path.startswith(key + ".") or path.startswith(key + "[")
               for key in EVIDENCE_EXEMPT)


def covered(path: str, fields: set[str]) -> bool:
    parts = path.split(".")
    return any(".".join(parts[:i]) in fields for i in range(len(parts), 0, -1))


def collect(vault: Path):
    protocols, sources, crops, templates = [], {}, {}, []
    for path in sorted(vault.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(vault).parts):
            continue
        meta = read_frontmatter(path)
        if not meta:
            continue
        kind = meta.get("type")
        if kind == "protocol" and isinstance(meta.get("ogp"), dict):
            protocols.append((path, meta))
        elif kind == "source" and meta.get("id"):
            sources[meta["id"]] = meta
        elif kind == "crop":
            crops[path] = meta
        elif kind == "template":
            templates.append((path, meta))
    return protocols, sources, crops, templates


def main() -> int:
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    vault = Path(argv[0]).expanduser() if argv else Path("/Users/linyi/Desktop/知耕/知耕")
    report_path = None
    if "--json" in sys.argv:
        report_path = Path(sys.argv[sys.argv.index("--json") + 1]).expanduser()

    problems: list[str] = []
    lines: list[str] = []

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    protocols, sources, crops, templates = collect(vault)

    # 1. OGP Schema
    invalid = 0
    for path, meta in protocols:
        errors = sorted(validator.iter_errors(meta["ogp"]), key=lambda e: list(e.path))
        if errors:
            invalid += 1
            problems.append(f"Schema 失败：{path.name} —— {errors[0].message[:120]}")
    lines.append(f"1. OGP Schema：{len(protocols) - invalid}/{len(protocols)} 通过")

    # 2. 证据覆盖
    naked = 0
    for path, meta in protocols:
        fields = {e.get("field") for e in (meta.get("evidence") or []) if isinstance(e, dict)}
        fields.discard(None)
        bare = [p for p, v in leaves(meta["ogp"]) if not exempt(p) and v not in (None, "") and not covered(p, fields)]
        if bare:
            naked += len(bare)
            problems.append(f"缺证据：{path.name} —— {bare[:6]}")
    lines.append(f"2. 证据覆盖：{'全部非空字段有依据' if not naked else f'{naked} 个字段无依据'}")

    # 3. 作物四法入口计数
    actual: dict[str, int] = {}
    for _, meta in protocols:
        name = meta.get("crop_name")
        if name:
            actual[name] = actual.get(name, 0) + 1
    mismatched = []
    for path in crops:
        text = path.read_text(encoding="utf-8-sig")
        match = re.search(r"\| 科证法 \| (?:(\d+) 份|暂无)", text)
        if not match:
            mismatched.append((path.name, "缺四法入口表"))
            continue
        declared = int(match.group(1) or 0)
        if declared != actual.get(path.stem, 0):
            mismatched.append((path.name, f"档案 {declared} 份 / 实际 {actual.get(path.stem, 0)} 份"))
    for name, detail in mismatched:
        problems.append(f"四法计数：{name} —— {detail}")
    lines.append(f"3. 作物四法计数：{len(crops)} 份档案，{len(mismatched)} 处不一致；协议 {len(protocols)} 份 / {len(actual)} 作物")

    # 4. 来源闭合
    used: dict[str, int] = {}
    for path, meta in protocols:
        for item in meta["ogp"].get("sources") or []:
            key = item.get("source_id")
            if key:
                used[key] = used.get(key, 0) + 1
    dangling = {k: v for k, v in used.items() if k not in sources}
    for key, count in dangling.items():
        problems.append(f"悬空来源：{key} 被 {count} 条证据引用，但索引里没有")
    lines.append(f"4. 来源闭合：索引 {len(sources)} 条，被引用 {len(used)} 条，悬空 {len(dangling)} 个")

    # 5. 应用种子数据是否覆盖协议用到的来源
    if SEED_SOURCES.exists():
        seed = {row["key"] for row in json.loads(SEED_SOURCES.read_text(encoding="utf-8"))}
        missing_seed = sorted(set(used) - seed)
        for key in missing_seed:
            problems.append(f"种子缺口：{key} 在 data/sources.json 里没有，单独导入协议目录会报 Source.DoesNotExist")
        lines.append(f"5. 应用种子：{len(seed)} 条，缺 {len(missing_seed)} 个协议依赖的来源")
    else:
        lines.append("5. 应用种子：未找到 data/sources.json，跳过")

    # 5.5 协议 crop_id 必须是应用里存在的作物主键，否则导入时外键失败
    crops_json = BASE / "data" / "crops.json"
    if crops_json.exists():
        keys = {row["key"] for row in json.loads(crops_json.read_text(encoding="utf-8"))}
        bad_crop = sorted({meta["ogp"].get("crop_id") for _, meta in protocols} - keys)
        for key in bad_crop:
            problems.append(f"作物主键不存在：crop_id={key} 不在 data/crops.json，导入会报 FOREIGN KEY constraint failed")
        lines.append(f"5.5 作物主键：{len(bad_crop)} 个协议 crop_id 找不到对应作物")

    # 6. 模板可导入性（父版本标识必须是 '<uuid>:v<n>' 字符串）
    bad_templates = []
    for path, _ in templates:
        text = path.read_text(encoding="utf-8-sig")
        for match in re.finditer(r"parent_version(?:_id)?:\s*(\S+)", text):
            value = match.group(1).strip().strip("'\"")
            if value in {"null", "~"}:
                continue
            if not re.fullmatch(r"[0-9a-fA-F-]{36}:v\d+", value):
                bad_templates.append((path.name, match.group(0)))
    for name, snippet in bad_templates:
        problems.append(f"模板格式：{name} —— {snippet} 不符合 '<uuid>:v<n>'")
    lines.append(f"6. 方法模板：{len(templates)} 份，父版本格式问题 {len(bad_templates)} 处")

    print("\n".join(lines))
    if problems:
        print("\n问题明细：")
        for item in problems:
            print("  -", item)
    else:
        print("\n全部检查通过。")

    if report_path:
        report_path.write_text(json.dumps(
            {"vault": str(vault), "summary": lines, "problems": problems},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\n报告已写入 {report_path}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
