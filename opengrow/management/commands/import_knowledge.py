import csv
import hashlib
import io
import json
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path

import yaml
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from opengrow.models import Crop, ImportReceipt, Protocol, Source, Version
from opengrow.protocols import home_gardening_conditions, production_conditions, save_version, validate_document

CROP_FIELDS = {"name", "category", "aliases", "botanical", "description", "priority"}
SOURCE_FIELDS = {"title", "kind", "publisher", "authors", "url", "publication_date", "standard_number",
                 "doi", "region", "license", "access", "notes", "standard_status", "status_checked_on"}


def read_records(path):
    content = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    if suffix == ".md":
        lines = content.splitlines()
        if not lines or lines[0].strip() != "---":
            return []
        end = next((i for i, line in enumerate(lines[1:], 1) if line.strip() in {"---", "..."}), None)
        if end is None:
            raise ValueError("YAML 属性缺少结束标记。")
        metadata = yaml.safe_load("\n".join(lines[1:end]))
        return [metadata] if isinstance(metadata, Mapping) and metadata.get("type") in {"crop", "source", "protocol"} else []
    if suffix == ".json":
        data = json.loads(content)
        if isinstance(data, dict) and "ogp_version" in data:
            return [{"type": "protocol", "ogp": data, "evidence": [
                {"source_id": item["source_id"], "field": item["field_path"], "locator": item["section_reference"],
                 "note": item["evidence_record"] or ""} for item in data["sources"]]}]
        entries = data if isinstance(data, list) else [data]
        return [entry for entry in entries if isinstance(entry, dict) and
                entry.get("type") in {"crop", "source", "protocol"}]
    if suffix == ".csv":
        reader = csv.DictReader(io.StringIO(content))
        if not {"type", "ogp", "evidence"}.issubset(reader.fieldnames or []):
            return []
        return [{**row, "ogp": json.loads(row["ogp"]), "evidence": json.loads(row["evidence"])} for row in reader]
    return []


def evidence_for(items):
    if not isinstance(items, list):
        raise ValueError("evidence 必须为数组。")
    result = []
    for item in items:
        locator, field, note = item["locator"], item["field"], item.get("note", "")
        if any(not isinstance(v, str) for v in (locator, field, note)) or not locator.strip() or len(locator) > 170 or len(field) > 170:
            raise ValueError("证据定位格式有误。")
        result.append((Source.objects.exclude(kind="portal").get(pk=item["source_id"]), field, locator, note))
    return result


def put_protocol(record, owner):
    if owner is None:
        raise ValueError("导入种植协议需要指定 --owner 用户名。")
    doc = deepcopy(record["ogp"])
    validate_document(doc)
    key, number = doc["protocol_id"], doc["protocol_version"]
    protocol = Protocol.objects.select_for_update().filter(pk=key).first()
    latest = None
    if protocol:
        if (not ImportReceipt.objects.filter(identity=f"protocol:{key}:1").exists()
                or protocol.owner_id != owner.pk or protocol.crop_id != doc["crop_id"]
                or protocol.method_id != doc["method_type"] or protocol.visibility != "private"):
            raise ValueError("协议 ID 已存在，由其他流程管理或身份不匹配。")
        latest = protocol.versions.first()
    if number != (latest.number + 1 if latest else 1):
        raise ValueError("请按版本顺序导入，从 v1 开始。")
    if not protocol:
        parent = None
        if doc["parent_protocol_id"]:
            old_version_id = doc["parent_version_id"]
            prefix = f"{doc['parent_protocol_id']}:v"
            if not old_version_id or not old_version_id.startswith(prefix) or not old_version_id[len(prefix):].isdecimal():
                raise ValueError("父协议版本标识无效。")
            parent = Version.objects.filter(number=int(old_version_id[len(prefix):]),
                                            protocol_id=doc["parent_protocol_id"]).first()
            if not parent or (parent.protocol.visibility == "private" and parent.protocol.owner_id != owner.pk):
                raise ValueError("未找到完全匹配的可访问父版本。原始 YAML 保留跨库引用。")
        protocol = Protocol.objects.create(
            pk=key, crop_id=doc["crop_id"], method_id=doc["method_type"], owner=owner, parent=parent,
            visibility=(doc.get("licensing") or {}).get("visibility") or "private",
        )
    doc["verification"].update(review_status="personal" if protocol.method_id == "personal" else "pending",
                               verification_status="unverified", reviewer=None, field_trial_records=None)
    doc["versioning"].update(review_records=None, release_date=None, superseded_by=None)
    version = save_version(
        protocol, doc, owner, expected=latest.pk if latest else None,
        evidence=evidence_for(record.get("evidence", [])), change=doc["versioning"]["change_log"] or "导入知识资料",
    )
    saved = Version.objects.filter(pk=version.pk)
    scene = ""
    if saved.filter(home_gardening_conditions()).exists():
        scene = Protocol.Scene.BALCONY
    elif saved.filter(production_conditions()).exists():
        scene = Protocol.Scene.FIELD
    if protocol.scene != scene:
        Protocol.objects.filter(pk=protocol.pk).update(scene=scene)


def put_record(record, path, owner):
    kind = record["type"]
    if kind == "protocol":
        doc = record["ogp"]
        identity = f"protocol:{doc['protocol_id']}:{doc['protocol_version']}"
    elif kind in {"crop", "source"}:
        identity = f"{kind}:{record['id']}"
    else:
        raise ValueError("type 需要是 crop、source 或 protocol。")
    digest = hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
    receipt = ImportReceipt.objects.filter(identity=identity).first()
    if receipt:
        if receipt.digest == digest:
            return "重复"
        raise ValueError(f"{identity} 同一标识有不同内容。")
    if kind == "protocol":
        put_protocol(record, owner)
    else:
        model, fields = (Crop, CROP_FIELDS) if kind == "crop" else (Source, SOURCE_FIELDS)
        key = record["id"]
        existing = model.objects.filter(pk=key).first()
        values = {name: record[name] for name in fields if name in record}
        if existing:
            if any(str(getattr(existing, name)) != str(value) for name, value in values.items()):
                raise ValueError(f"{identity} 与现有数据冲突。")
            return "重复"
        entry = model(key=key, **values)
        entry.full_clean()
        entry.save()
    ImportReceipt.objects.create(identity=identity, digest=digest, path=path[:500])
    return "就绪"


class Command(BaseCommand):
    help = "Preview or import OGP Markdown, CSV or JSON without modifying input files."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--owner")
        parser.add_argument("--report", type=Path)

    def handle(self, *args, **options):
        root = options["path"]
        if not root.exists():
            raise CommandError("找不到输入文件或文件夹。")
        if options["report"] and options["report"].exists():
            raise CommandError("请选择一个尚不存在的报告路径。")
        owner = get_user_model().objects.filter(username=options["owner"]).first() if options["owner"] else None
        if options["owner"] and owner is None:
            raise CommandError("指定的所有者不存在。")
        files = sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink() and
                       not any(part.startswith(".") for part in p.relative_to(root).parts)) if root.is_dir() else [root]
        loaded, report = [], []
        for path in files:
            if path.suffix.lower() not in {".md", ".json", ".csv"}:
                continue
            name = path.relative_to(root).as_posix() if root.is_dir() else path.name
            try:
                if path.stat().st_size > 5 * 1024 * 1024:
                    raise ValueError("导入文件超过 5 MB。")
                loaded.extend((name, entry) for entry in read_records(path))
            except (ValueError, KeyError, OSError, yaml.YAMLError) as error:
                report.append({"path": name, "status": "冲突", "detail": str(error)})
        def sort_key(item):
            record = item[1]
            if not isinstance(record, dict):
                return (3, "", 0)
            doc = record.get("ogp")
            if not isinstance(doc, dict):
                return ({"crop": 0, "source": 1}.get(record.get("type"), 3), "", 0)
            number = doc.get("protocol_version")
            return (2, str(doc.get("protocol_id")), number if isinstance(number, int) else 0)
        with transaction.atomic():
            for path, record in sorted(loaded, key=sort_key):
                try:
                    if not isinstance(record, dict):
                        raise ValueError("记录应为对象。")
                    with transaction.atomic():
                        status = put_record(record, path, owner)
                    report.append({"path": path, "status": "已导入" if options["apply"] and status == "就绪" else status})
                except (ValidationError, IntegrityError, ValueError, KeyError, TypeError, Source.DoesNotExist) as error:
                    report.append({"path": path, "status": "冲突", "detail": str(error)})
            if not options["apply"]:
                transaction.set_rollback(True)
        text = json.dumps(report, indent=2, ensure_ascii=False)
        if options["report"]:
            with options["report"].open("x", encoding="utf-8") as output:
                output.write(text + "\n")
        self.stdout.write(text)
        if any(row["status"] == "冲突" for row in report):
            raise CommandError("存在导入冲突，详见报告。")
