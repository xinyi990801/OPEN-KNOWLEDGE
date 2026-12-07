"""乡建 DAO（xjdao）接入视图：登录、回调、分享到社区广场。"""
from __future__ import annotations

import uuid
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from . import xjdao
from .models import Version, XjdaoIdentity, XjdaoPost

SESSION_STATE = "xjdao_state"
SESSION_VERIFIER = "xjdao_verifier"
SESSION_NEXT = "xjdao_next"


def _safe_next(request, value: str) -> str:
    if value and url_has_allowed_host_and_scheme(value, {request.get_host()}, require_https=request.is_secure()):
        return value
    return reverse("home")


def _config_context() -> dict:
    cfg = xjdao.config()
    return {
        "configured": xjdao.is_configured(),
        "frontend_origin": cfg["frontend_origin"],
        "redirect_uri": cfg["redirect_uri"],
        "public_base_url": cfg["public_base_url"],
        "publish_url": "https://xjdao.net/compose",
    }


def start(request):
    """发起 xjdao OAuth：生成 state + PKCE，跳转授权页。"""
    if not xjdao.is_configured():
        return render(request, "dao_unavailable.html", _config_context(), status=503)
    verifier, challenge = xjdao.new_pkce()
    state = xjdao.secrets.token_urlsafe(32) if hasattr(xjdao, "secrets") else uuid.uuid4().hex
    request.session[SESSION_STATE] = state
    request.session[SESSION_VERIFIER] = verifier
    request.session[SESSION_NEXT] = _safe_next(request, request.GET.get("next", ""))
    return redirect(xjdao.authorize_url(state, challenge))


def callback(request):
    """处理回调：校验 state、换码、取 UserInfo、建立本地会话。"""
    if not xjdao.is_configured():
        return render(request, "dao_unavailable.html", _config_context(), status=503)
    error = request.GET.get("error", "")
    state = request.GET.get("state", "")
    expected = request.session.pop(SESSION_STATE, "")
    verifier = request.session.pop(SESSION_VERIFIER, "")
    next_url = request.session.pop(SESSION_NEXT, "") or reverse("home")
    if error:
        messages.warning(request, "你取消了乡建 DAO 授权。" if error == "access_denied" else f"授权失败：{error}")
        return redirect(_safe_next(request, next_url))
    if not state or not expected or state != expected or not verifier:
        return HttpResponseBadRequest("登录状态校验失败，请重新发起授权。")
    code = request.GET.get("code", "")
    if not code:
        return HttpResponseBadRequest("缺少授权码，请重新发起授权。")
    try:
        token = xjdao.exchange_code(code, verifier)
        info = xjdao.userinfo(token["access_token"])
    except xjdao.XjdaoError as exc:
        messages.error(request, f"乡建 DAO 登录失败：{exc}")
        return redirect(_safe_next(request, next_url))
    sub = str(info["sub"])
    identity = XjdaoIdentity.objects.filter(issuer=xjdao.config()["api_origin"], sub=sub).select_related("user").first()
    user = identity.user if identity else (request.user if request.user.is_authenticated else None)
    if user is None:
        username = f"xjdao_{sub}"[:150]
        user, _ = get_user_model().objects.get_or_create(username=username)
    if identity is None:
        identity = XjdaoIdentity(user=user, issuer=xjdao.config()["api_origin"], sub=sub)
    expires_in = int(token.get("expires_in") or 900)
    identity.handle = info.get("handle") or identity.handle
    identity.scope = token.get("scope") or ""
    identity.access_token = token["access_token"]
    identity.token_expires_at = timezone.now() + timedelta(seconds=expires_in)
    identity.save()
    auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    messages.success(request, f"已连接乡建 DAO：{identity.handle or sub}")
    return redirect(_safe_next(request, next_url))


def _version_for(request, key, number):
    version = get_object_or_404(Version.objects.select_related("protocol", "protocol__crop"), protocol_id=key, number=number)
    protocol = version.protocol
    if protocol.visibility == "private" and request.user.pk != protocol.owner_id and not request.user.is_staff:
        return None
    licensing = version.document.get("licensing") or {}
    if licensing.get("visibility") == "private" and request.user.pk != protocol.owner_id and not request.user.is_staff:
        return None
    return version


def _default_text(version, public_base_url: str) -> tuple[str, str]:
    protocol = version.protocol
    title = version.document.get("protocol_title", "")
    region = (version.document.get("region") or {}).get("province") or ""
    method = protocol.method
    text = f"【知耕 OpenGrow】{title}（v{version.number}）\n{region} · {method} · 待农业专业审核、未验证。"
    article_url = ""
    if public_base_url.startswith("https://"):
        article_url = f"{public_base_url}{reverse('version', args=[protocol.pk, version.number])}"
    return text[:300], article_url


@login_required
@require_http_methods(["GET", "POST"])
def share(request, key, number):
    version = _version_for(request, key, number)
    if version is None:
        messages.error(request, "这个协议不可见，无法分享。")
        return redirect("home")
    cfg = _config_context()
    text, article_url = _default_text(version, cfg["public_base_url"])
    if not cfg["configured"]:
        return render(request, "xjdao_share.html", {**cfg, "version": version, "text": text,
                                                    "article_url": article_url, "posts": []}, status=503)
    identity = getattr(request.user, "xjdao_identity", None)
    licensing = version.document.get("licensing") or {}
    if not licensing.get("redistribution_allowed"):
        messages.error(request, "这个版本没有允许站外再分发，不能发布到乡建 DAO。")
        return redirect("version", key=version.protocol_id, number=version.number)
    if request.method == "POST":
        if not identity or not identity.access_token or (identity.token_expires_at and identity.token_expires_at <= timezone.now()):
            messages.info(request, "需要重新授权乡建 DAO（登录有效期约 15 分钟）。")
            return redirect(reverse("xjdao_start") + "?next=" + reverse("xjdao_share", args=[version.protocol_id, version.number]))
        text = (request.POST.get("text") or "").strip()
        article_url = (request.POST.get("article_url") or "").strip()
        if not text and not article_url:
            messages.error(request, "正文和文章链接至少填一项。")
        elif len(text) > 300:
            messages.error(request, "正文最多 300 字。")
        else:
            post = XjdaoPost(user=request.user, protocol=version.protocol, version=version,
                             idempotency_key=uuid.uuid4().hex, text=text, article_url=article_url)
            post.save()
            try:
                result = xjdao.publish_post(
                    identity.access_token, text=text,
                    article={"url": article_url} if article_url else None,
                    idempotency_key=post.idempotency_key,
                )
                post.status = XjdaoPost.Status.SUCCEEDED
                post.post_uri = result.get("uri", "")
                post.cid = result.get("cid", "")
                post.post_url = result.get("post_url", "")
                post.save()
                messages.success(request, "已发布到乡建 DAO 社区广场。")
            except xjdao.XjdaoError as exc:
                post.status = XjdaoPost.Status.FAILED
                post.error = str(exc)[:500]
                post.save()
                messages.error(request, f"发布失败：{exc}")
                if exc.status == 401:
                    messages.info(request, "访问令牌可能已过期，请重新授权后再试。")
    posts = request.user.xjdao_posts.select_related("version").order_by("-created_at")[:5]
    return render(request, "xjdao_share.html", {**cfg, "version": version, "text": text,
                                                "article_url": article_url, "posts": posts})


@login_required
@require_http_methods(["GET", "POST"])
def compose(request):
    """Publish a community text/article card to xjdao; works without protocol version."""
    cfg = _config_context()
    initial_text = (request.GET.get("text") or "").strip()[:300]
    initial_url = (request.GET.get("article_url") or "").strip()
    if request.method == "POST":
        text = (request.POST.get("text") or "").strip()
        article_url = (request.POST.get("article_url") or "").strip()
        if not text and not article_url:
            messages.error(request, "正文和文章链接至少填一项。")
        elif len(text) > 300:
            messages.error(request, "正文最多 300 字。")
        elif article_url and not article_url.startswith("https://"):
            messages.error(request, "文章链接必须是 HTTPS。")
        elif not cfg["configured"]:
            messages.error(request, "服务端尚未配置乡建 DAO 凭证，可先复制文案到乡建发布页。")
        else:
            identity = getattr(request.user, "xjdao_identity", None)
            if not identity or not identity.access_token or (identity.token_expires_at and identity.token_expires_at <= timezone.now()):
                messages.info(request, "请先连接乡建 DAO（授权约 15 分钟有效）。")
                return redirect(reverse("xjdao_start") + "?next=" + reverse("xjdao_compose"))
            post = XjdaoPost(user=request.user, kind=(request.GET.get("kind") or "community")[:20],
                             idempotency_key=uuid.uuid4().hex, text=text,
                             article_url=article_url)
            post.save()
            try:
                result = xjdao.publish_post(
                    identity.access_token, text=text,
                    article={"url": article_url} if article_url else None,
                    idempotency_key=post.idempotency_key,
                )
                post.status = XjdaoPost.Status.SUCCEEDED
                post.post_uri = result.get("uri", "")
                post.cid = result.get("cid", "")
                post.post_url = result.get("post_url", "")
                post.save()
                messages.success(request, "已发布到乡建 DAO 社区广场。")
                return redirect("xjdao_compose")
            except xjdao.XjdaoError as exc:
                post.status = XjdaoPost.Status.FAILED
                post.error = str(exc)[:500]
                post.save()
                messages.error(request, f"发布失败：{exc}")
    posts = request.user.xjdao_posts.order_by("-created_at")[:5]
    return render(request, "xjdao_compose.html", {
        **cfg, "text": request.POST.get("text", initial_text) if request.method == "POST" else initial_text,
        "article_url": request.POST.get("article_url", initial_url) if request.method == "POST" else initial_url,
        "identity": getattr(request.user, "xjdao_identity", None), "posts": posts,
    })


@login_required
def posts(request):
    rows = request.user.xjdao_posts.select_related("protocol", "version").order_by("-created_at")
    return render(request, "xjdao_posts.html", {"posts": rows, **_config_context()})
