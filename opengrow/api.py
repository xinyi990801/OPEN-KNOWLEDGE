"""闭环机制的 JSON 接口。

路由见 05 技术/闭环机制-应用侧约定 §二：
复制、差异、问题、补充、审核、已验证、贡献账本。
"""

import json
from copy import deepcopy

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .closure import VerifyError, diff_documents, ledger_summary, record, verify_version
from .models import ContributorLedger, Fork, Issue, Protocol, Version
from .protocols import can_copy, can_view, document_for_use, save_version
from .views import readable


def _body(request):
    if request.content_type == "application/json" and request.body:
        try:
            return json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return {}
    return request.POST.dict()


def _version(protocol_key, number):
    return get_object_or_404(
        Version.objects.select_related("protocol"),
        protocol_id=protocol_key, number=number,
    )


@login_required
@require_POST
@transaction.atomic
def fork(request, key, number):
    """复制协议为新草稿，写 parent 与 Fork 记录。"""
    base = _version(key, number)
    if base.protocol.method_id == "supplement" or not readable(base, request.user) or not can_copy(base):
        raise Http404
    child = Protocol.objects.create(
        crop=base.protocol.crop, method_id="personal", owner=request.user, parent=base,
        visibility="private", scene=base.protocol.scene,
    )
    document = deepcopy(document_for_use(base))
    document["protocol_title"] = f"{base.document.get('protocol_title', '')[:240]} · 我的方案"
    document["verification"].update(
        review_status="personal", verification_status="unverified", evidence_type="personal",
        reviewer=None, field_trial_records=None,
    )
    document["licensing"].update(
        license_type="未开放再许可", modification_allowed=False, redistribution_allowed=False,
    )
    child_version = save_version(child, document, request.user, inherit=base, change=f"复制自 v{base.number}")
    diff = diff_documents(base.document, child_version.document)
    Fork.objects.create(child=child, parent_version=base, diff_summary={"fields": len(diff)})
    record(request.user, "fork", "protocol", child.pk, note=f"复制自 v{base.number}")
    return JsonResponse({
        "child_protocol": str(child.pk),
        "child_version": child_version.number,
        "parent_version": base.number,
        "changed_fields": len(diff),
    }, status=201)


@require_GET
def diff(request, key):
    """当前协议版本与其来源版本的字段级差异。?base=<uuid>:<v> 可显式指定。"""
    protocol = get_object_or_404(Protocol, pk=key)
    latest = protocol.versions.order_by("-number").first()
    if latest is None or not readable(latest, request.user):
        raise Http404
    base = None
    raw = request.GET.get("base")
    if raw:
        try:
            base_key, base_number = raw.rsplit(":", 1)
            base = _version(base_key, int(base_number))
        except (ValueError, ValidationError, Http404):
            raise Http404 from None
    elif protocol.parent_id:
        base = protocol.parent
    if base is None or not readable(base, request.user):
        raise Http404
    changes = diff_documents(base.document, latest.document)
    groups = {}
    for item in changes:
        groups.setdefault(item["field"].split(".")[0], []).append(item)
    return JsonResponse({
        "protocol": str(protocol.pk),
        "base": {"protocol": str(base.protocol_id), "version": base.number},
        "target": {"protocol": str(protocol.pk), "version": latest.number},
        "groups": groups,
        "changed_fields": len(changes),
    })


@login_required
@require_POST
def issue_create(request):
    payload = _body(request)
    protocol = get_object_or_404(Protocol, pk=payload.get("protocol"))
    number = payload.get("version")
    try:
        version = protocol.versions.get(number=int(number))
    except (TypeError, ValueError, Version.DoesNotExist):
        return JsonResponse({"error": "必须绑定具体协议版本。"}, status=400)
    if not readable(version, request.user):
        raise Http404
    symptom = (payload.get("symptom") or "").strip()
    if not symptom:
        return JsonResponse({"error": "请填写观察到的症状。"}, status=400)
    issue = Issue.objects.create(
        protocol=protocol, version=version, reporter=request.user,
        is_anonymous=str(payload.get("is_anonymous", "")).lower() in {"1", "true", "on", "yes"},
        stage=(payload.get("stage") or "")[:40],
        symptom=symptom,
        treatment=(payload.get("treatment") or ""),
        conclusion=(payload.get("conclusion") or ""),
        field_paths=[item for item in (payload.get("field_paths") or []) if isinstance(item, str)][:20],
        photos=[item for item in (payload.get("photos") or []) if isinstance(item, str)][:10],
    )
    record(request.user, "issue", "issue", issue.pk, note=f"v{version.number}")
    return JsonResponse({"id": issue.pk, "status": issue.status}, status=201)


@require_GET
def issue_list(request, key):
    protocol = get_object_or_404(Protocol, pk=key)
    if not can_view(protocol, request.user):
        raise Http404
    rows = protocol.issues.select_related("version")
    if not request.user.is_staff and not (request.user.is_authenticated and request.user.pk == protocol.owner_id):
        rows = rows.filter(version__document__licensing__visibility__in=["public", "preview"])
    rows = rows[:50]
    return JsonResponse({"issues": [{
        "id": row.pk,
        "version": row.version.number,
        "status": row.status,
        "stage": row.stage,
        "symptom": row.symptom,
        "treatment": row.treatment,
        "conclusion": row.conclusion,
        "reporter": "匿名" if row.is_anonymous or row.reporter_id is None else row.reporter_id,
        "created": row.created.isoformat(),
    } for row in rows]})


@login_required
@require_POST
def verify(request, key, number):
    version = _version(key, number)
    if not (request.user.is_staff or request.user.has_perm("opengrow.publish_protocol")):
        return JsonResponse({"error": "仅审核角色可标记已验证。"}, status=403)
    payload = _body(request)
    try:
        verify_version(version, request.user, payload.get("evidence"))
    except VerifyError as error:
        return JsonResponse({"error": str(error)}, status=400)
    return JsonResponse({
        "verified_at": version.verified_at.isoformat(),
        "evidence": version.verify_evidence,
    })


@login_required
@require_GET
def contributor(request, pk):
    from django.contrib.auth import get_user_model
    user = get_object_or_404(get_user_model(), pk=pk)
    if user.pk != request.user.pk and not request.user.is_staff and not request.user.has_perm("opengrow.view_ops_stats"):
        return JsonResponse({"error": "只能查看自己的贡献账本。"}, status=403)
    return JsonResponse(ledger_summary(user))
