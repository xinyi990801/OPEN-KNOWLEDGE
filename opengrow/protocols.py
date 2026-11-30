import json
from copy import deepcopy

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from jsonschema import Draft202012Validator, FormatChecker

from .models import Evidence, Protocol, Source, Version

SCHEMA = json.loads((settings.BASE_DIR / "OGP.schema.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
SECTIONS = ("region", "environment", "timing", "cultivation", "planting", "management",
            "harvest", "verification", "versioning", "licensing")
EDITABLE = SECTIONS[:7] + ("steps",)
SECTION_LABELS = dict(zip(SECTIONS, ("地域条件", "环境条件", "种植时间", "种植环境", "整地及播种",
                    "生长管理", "轮作及采收", "验证与审核", "版本管理", "开放授权")))
FIELD_LABELS = {
    "country": "国家", "province": "省级地区", "city": "城市", "county": "区县",
    "regional_description": "适用范围", "sowing_window": "播种窗口", "transplanting_window": "定植窗口",
    "harvest_window": "采收窗口", "growing_days": "生育周期", "cultivation_type": "栽培类型",
    "open_field": "露地", "greenhouse": "设施", "sowing_depth": "播种深度", "plant_spacing": "株距",
    "row_spacing": "行距", "bed_width": "垄面宽", "bed_height": "垄高", "air_temperature": "气温",
    "soil_type": "土壤类型", "soil_ph": "土壤 pH", "drainage_requirements": "排水要求",
    "irrigation_requirements": "用水条件", "maturity_indicators": "成熟判断", "harvest_method": "采收方法",
    "limitations": "已知局限性", "review_status": "审核状态", "verification_status": "实践验证",
    "evidence_type": "证据类型", "timing_notes": "时间备注", "germination_temperature": "出苗前气温",
    "fertilization_plan": "施肥方案", "license_type": "授权", "sowing_method": "播种方法",
    "soil_preparation": "整地方法", "frost_conditions": "霜冻条件", "seasonal_conditions": "季节条件",
    "irrigation_method": "灌溉方式", "planting_density": "种植密度", "safety_notes": "安全说明",
    "storage_conditions": "贮藏条件", "phenological_indicators": "物候判断", "traditional_solar_terms": "节气",
}
STATUS = {"pending": "待专业审核", "approved": "已审核发布", "personal": "个人实践",
          "unverified": "未实践验证", "guidance": "农业技术指导", "community": "社区补充"}


def empty_document():
    return {**{section: dict.fromkeys(SCHEMA["properties"][section]["properties"]) for section in SECTIONS},
            "sources": [], "steps": [], "variety_id": None}


def validate_document(document):
    for error in VALIDATOR.iter_errors(document):
        raise ValidationError(f"{error.json_path} · {error.message}")
    for section in EDITABLE[:-1]:
        for key, value in document[section].items():
            if isinstance(value, dict) and value.get("min") is not None and value.get("max") is not None:
                if value["min"] > value["max"]:
                    raise ValidationError(f"{section}.{key} · 最小值超过最大值")
            if isinstance(value, dict) and value.get("start_date") and value.get("end_date"):
                if value["start_date"] > value["end_date"]:
                    raise ValidationError(f"{section}.{key} · 起始日期晚于截止日期")


def home_gardening_conditions():
    condition = Q(document__cultivation__balcony=True)
    for word in ("家庭小院", "庭院", "阳台"):
        condition |= (Q(document__protocol_title__icontains=word) |
                      Q(document__cultivation__cultivation_type__icontains=word))
    return condition & ~Q(document__cultivation__greenhouse=True)


def production_conditions():
    return Q(document__cultivation__greenhouse=True) | Q(document__cultivation__open_field=True)


def can_view(protocol, user):
    return protocol.visibility != "private" or (user.is_authenticated and (
        user.pk == protocol.owner_id or user.is_staff))


def can_copy(version):
    return version.document["licensing"]["modification_allowed"] is True


def value_at(document, path):
    group, _, field = path.partition(".")
    value = document.get(group)
    return value.get(field) if field and isinstance(value, dict) else value


def source_reference(source, field, locator, note):
    return {"field_path": field, "source_id": source.key, "source_type": source.kind, "source_title": source.title,
            "publisher": source.publisher or None, "author": source.authors or None,
            "publication_date": source.publication_date.isoformat() if source.publication_date else None,
            "source_url": source.url, "standard_number": source.standard_number or None, "doi": source.doi or None,
            "page_reference": None, "section_reference": locator, "evidence_record": note,
            "license": source.license, "access_status": source.access}


def document_for_use(version):
    document = version.document
    references = document["sources"]
    if all(reference.get("field_path") for reference in references):
        return document
    # Older snapshots omitted the field path. Recover it from version evidence.
    stored = {(ref["source_id"], ref["section_reference"], ref["evidence_record"]): ref for ref in references}
    result = []
    for item in version.evidence.select_related("source").order_by("pk"):
        key = item.source_id, item.locator, item.note
        result.append({**source_reference(item.source, item.field, item.locator, item.note),
                       **stored.get(key, {}), "field_path": item.field})
    if not result:
        return document
    return {**document, "sources": result}


@transaction.atomic
def save_version(protocol, content, author=None, expected=None, evidence=(), change=None, inherit=None):
    protocol = Protocol.objects.select_for_update().get(pk=protocol.pk)
    latest = protocol.versions.first()
    if (latest.pk if latest else None) != expected:
        raise ValidationError("协议已有新的版本，请重新打开后再提交。")
    number = latest.number + 1 if latest else 1
    reference = protocol.parent
    now = timezone.now().isoformat()
    document = deepcopy(content)
    document.update({
        "ogp_version": "1.0", "protocol_id": str(protocol.pk), "protocol_version": number,
        "method_type": protocol.method_id, "crop_id": protocol.crop_id,
        "author_id": str(author.pk) if author else None,
        "parent_protocol_id": str(reference.protocol_id) if reference else None,
        "parent_version_id": f"{reference.protocol_id}:v{reference.number}" if reference else None,
        "created_at": protocol.created.isoformat(), "updated_at": now,
    })
    document["versioning"].update(version_number=number, parent_version=f"{protocol.pk}:v{latest.number}" if latest else None,
                                   change_log=change)
    document["licensing"]["visibility"] = protocol.visibility
    if protocol.visibility != "private":
        document["region"].update(latitude=None, longitude=None)
    candidates = list(evidence)
    if inherit:
        candidates += [(item.source, item.field, item.locator, item.note)
                       for item in inherit.evidence.select_related("source")
                       if value_at(inherit.document, item.field) is not None
                       and value_at(inherit.document, item.field) == value_at(document, item.field)]
    unique = {(source.pk, field, loc, note): (source, field, loc, note) for source, field, loc, note in candidates}
    for source, field, loc, note in unique.values():
        group, dot, name = field.partition(".")
        if field != "steps" and (group not in EDITABLE[:-1] or not dot or name not in document[group]):
            raise ValidationError(f"无效的协议证据路径 · {field}")
        if value_at(document, field) is None or not loc.strip():
            raise ValidationError(f"证据字段缺少值或原文定位 · {field}")
    document["sources"] = [source_reference(source, field, locator, note)
                           for source, field, locator, note in unique.values()]
    validate_document(document)
    version = Version.objects.create(protocol=protocol, number=number, previous=latest, document=document,
                                     author=author)
    Evidence.objects.bulk_create([Evidence(version=version, source=source, field=field, locator=loc, note=note)
                                  for source, field, loc, note in unique.values()])
    return version


@transaction.atomic
def submit_supplement(base, author, path, value, reason):
    protocol = base.protocol
    group, _, field = path.partition(".")
    if group not in EDITABLE[:-1] or field not in base.document[group] or field in {"latitude", "longitude"}:
        raise ValidationError("请选择可补充的字段。")
    old = base.document[group][field]
    if old == value:
        raise ValidationError("补充内容需要与原值不同。")
    proposal = deepcopy(document_for_use(base))
    proposal[group][field] = value
    validate_document(proposal)
    child = Protocol.objects.create(crop=protocol.crop, method_id="supplement", owner=author, parent=base,
                                    scene=protocol.scene)
    content = empty_document()
    content.update(protocol_title=f"补充 · {base.document['protocol_title']}"[:255])
    content[group][field] = value
    content["verification"].update(review_status="pending", verification_status="unverified", evidence_type="community")
    save_version(child, content, author, change=reason)
    from .models import Contribution
    return Contribution.objects.create(base=base, supplement=child, author=author,
                                       patch={"field": path, "before": old, "after": value}, reason=reason)


@transaction.atomic
def review_supplement(contribution, reviewer, accept, note, source=None, locator=""):
    from .models import Contribution
    item = Contribution.objects.select_for_update().get(pk=contribution.pk)
    if not reviewer.is_staff or item.status != "pending":
        raise ValidationError("当前补充无法审核。")
    if accept:
        base = item.base
        protocol = Protocol.objects.select_for_update().get(pk=base.protocol_id)
        if protocol.method_id == "scientific" and (not source or not locator.strip() or source.access != "public"
                                                  or source.standard_status in {"withdrawn", "superseded"}):
            raise ValidationError("科证法修订需要补充公开原文与定位。")
        updated = deepcopy(base.document)
        group, field = item.patch["field"].split(".", 1)
        updated[group][field] = item.patch["after"]
        updated["verification"].update(review_status="personal" if protocol.method_id == "personal" else "pending",
                                       verification_status="unverified", reviewer=None, field_trial_records=None)
        if protocol.method_id == "scientific" and protocol.visibility == "public":
            protocol.visibility = "preview"
            protocol.save(update_fields=["visibility"])
        item.result = save_version(protocol, updated, reviewer, expected=base.pk, inherit=base, change=item.reason,
                                   evidence=[(source, item.patch["field"], locator, note)] if source else [])
        if protocol.visibility != "private":
            child = item.supplement
            draft = child.versions.first()
            child.visibility = "preview"
            child.save(update_fields=["visibility"])
            save_version(child, draft.document, reviewer, expected=draft.pk, change="补充已采纳",
                         evidence=[(source, item.patch["field"], locator, note)] if source else [])
    item.status = "accepted" if accept else "declined"
    item.reviewer = reviewer
    item.review_note = note
    item.reviewed_at = timezone.now()
    item.save()
    return item

