"""闭环机制的页面视图：问题记录、与来源版本的差异。"""

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .closure import diff_documents, record
from .models import Issue, Protocol, Version
from .views import readable


def _version(key, number):
    return get_object_or_404(
        Version.objects.select_related("protocol"), protocol_id=key, number=number
    )


@require_http_methods(["GET", "POST"])
def issues(request, key, number):
    version = _version(key, number)
    protocol = version.protocol
    if not readable(version, request.user):
        raise Http404
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        symptom = (request.POST.get("symptom") or "").strip()
        if not symptom:
            messages.error(request, "请填写观察到的症状。")
        else:
            issue = Issue.objects.create(
                protocol=protocol, version=version, reporter=request.user,
                is_anonymous=request.POST.get("is_anonymous") == "on",
                stage=(request.POST.get("stage") or "")[:40],
                symptom=symptom,
                treatment=(request.POST.get("treatment") or ""),
                conclusion=(request.POST.get("conclusion") or ""),
            )
            if not issue.is_anonymous:
                record(request.user, "issue", "issue", issue.pk, note=f"v{version.number}")
            messages.success(request, "问题已记录，感谢反馈。")
            return redirect("issues", key=protocol.pk, number=version.number)
    rows = version.issues.select_related("reporter")[:50]
    return render(request, "issues.html", {
        "p": protocol, "v": version, "issues": rows,
    })


def fork_diff(request, key):
    """当前版本与来源版本（或其父版本）的字段级差异。"""
    protocol = get_object_or_404(Protocol, pk=key)
    latest = protocol.versions.order_by("-number").first()
    if latest is None or not readable(latest, request.user):
        raise Http404
    base = protocol.parent
    raw = request.GET.get("base")
    if raw:
        try:
            base_key, base_number = raw.rsplit(":", 1)
            base = _version(base_key, int(base_number))
        except (ValueError, ValidationError, Http404):
            raise Http404 from None
    if base is None or not readable(base, request.user):
        raise Http404
    changes = diff_documents(base.document, latest.document)
    groups = {}
    for item in changes:
        groups.setdefault(item["field"].split(".")[0], []).append(item)
    return render(request, "fork_diff.html", {
        "p": protocol, "v": latest, "base": base,
        "base_protocol": base.protocol, "groups": groups, "count": len(changes),
    })
