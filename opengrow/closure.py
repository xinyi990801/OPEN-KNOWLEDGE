"""闭环机制的应用侧实现：字段级 diff、贡献记账、已验证校验。

约定见 05 技术/闭环机制-应用侧约定。
"""

from django.db import transaction
from django.utils import timezone

from .models import ContributorLedger, Issue, Trial, Version

GROUPS = ("timing", "planting", "management", "harvest", "environment", "cultivation")

POINTS = {"fork": 3, "issue": 2, "contribution": 4, "review": 2, "trial": 2}


class VerifyError(ValueError):
    pass


def _plain(value):
    """把 qty/window 这类结构折叠成可比较的原值，避免格式差异被当成改动。"""
    if isinstance(value, dict):
        if "original_value" in value:
            unit = value.get("original_unit") or ""
            return f"{value.get('original_value')}{unit}".strip()
        if "description" in value and "months" in value:
            months = ",".join(str(m) for m in (value.get("months") or []))
            return f"{months}|{value.get('description') or ''}".strip()
        return {k: _plain(v) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def flatten(document, groups=GROUPS):
    flat = {}
    for group in groups:
        block = (document or {}).get(group) or {}
        if not isinstance(block, dict):
            continue
        for key, value in block.items():
            flat[f"{group}.{key}"] = _plain(value)
    return flat


def diff_documents(base_document, new_document, groups=GROUPS):
    """字段级差异：before / after / kind（added|removed|changed）。"""
    base = flatten(base_document, groups)
    new = flatten(new_document, groups)
    changes = []
    for field in sorted(set(base) | set(new)):
        before = base.get(field)
        after = new.get(field)
        if before == after:
            continue
        kind = "added" if field not in base else "removed" if field not in new else "changed"
        changes.append({"field": field, "before": before, "after": after, "kind": kind})
    return changes


def record(user, action, target_kind, target_id, note=""):
    """写贡献账本。未登录（如匿名反馈）不记。"""
    if user is None or not getattr(user, "pk", None):
        return None
    return ContributorLedger.objects.create(
        user=user, action=action, target_kind=target_kind, target_id=str(target_id),
        points=POINTS.get(action, 1), note=note[:200],
    )


def ledger_summary(user):
    rows = ContributorLedger.objects.filter(user=user)
    by_action = {}
    for action, label in ContributorLedger.Action.choices:
        count = rows.filter(action=action).count()
        if count:
            by_action[action] = {"label": label, "count": count,
                                 "points": count * POINTS.get(action, 1)}
    return {
        "user": user.pk,
        "total_points": sum(item["points"] for item in by_action.values()),
        "by_action": by_action,
        "recent": [
            {"action": row.action, "target_kind": row.target_kind, "target_id": row.target_id,
             "points": row.points, "created": row.created.isoformat()}
            for row in rows[:20]
        ],
    }


@transaction.atomic
def verify_version(version, user, evidence):
    """升级为已验证：必须先附证据链接，才能改状态。"""
    evidence = [item for item in (evidence or []) if isinstance(item, dict) and item.get("url")]
    if not evidence:
        raise VerifyError("已验证必须附至少一条证据链接，不能只改状态字段。")
    allowed = {row.source.url for row in version.evidence.select_related("source") if row.source.url}
    if not allowed:
        raise VerifyError("这个版本还没有关联可核对的原文证据，不能直接标记已验证。")
    if any(item["url"] not in allowed for item in evidence):
        raise VerifyError("验证证据必须来自该版本已关联的原文链接，不能填任意链接。")
    if version.verified_at:
        raise VerifyError("该版本已经标记为已验证。")
    version.verified_at = timezone.now()
    version.verified_by = user
    version.verify_evidence = evidence
    document = dict(version.document)
    document["verification"] = {**document.get("verification", {}),
                                 "verification_status": "verified", "review_status": "reviewed",
                                 "verified_at": version.verified_at.isoformat()}
    version.document = document
    version.save(update_fields=["verified_at", "verified_by", "verify_evidence", "document"])
    record(user, "review", "version", version.pk, note="升级已验证")
    return version
