"""乡建 DAO（xjdao）接入客户端：OAuth 授权码 + PKCE + 发帖。

凭证全部从环境变量读取，不在仓库中保存。
文档：https://github.com/xjdao2025/integration
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_ORIGIN = "https://xjdao.net"
DEFAULT_SCOPE = "identity profile posts:write"


class XjdaoError(Exception):
    """接入层错误；携带面向用户的简短说明。"""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def config() -> dict:
    return {
        "frontend_origin": os.environ.get("XJDAO_FRONTEND_ORIGIN", "").strip() or DEFAULT_ORIGIN,
        "api_origin": os.environ.get("XJDAO_API_ORIGIN", "").strip() or DEFAULT_ORIGIN,
        "client_id": os.environ.get("XJDAO_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("XJDAO_CLIENT_SECRET", "").strip(),
        "redirect_uri": os.environ.get("XJDAO_REDIRECT_URI", "").strip(),
        "public_base_url": os.environ.get("OPENGROW_PUBLIC_BASE_URL", "").strip().rstrip("/"),
    }


def is_configured() -> bool:
    c = config()
    return bool(c["client_id"] and c["client_secret"] and c["redirect_uri"])


def new_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def authorize_url(state: str, challenge: str, scope: str = DEFAULT_SCOPE) -> str:
    c = config()
    params = {
        "client_id": c["client_id"],
        "redirect_uri": c["redirect_uri"],
        "response_type": "code",
        "scope": scope,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return c["frontend_origin"].rstrip("/") + "/oauth/authorize?" + urllib.parse.urlencode(params)


def _request(url: str, *, data: bytes | None = None, headers: dict | None = None, timeout: int = 12):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8", "ignore")
            return response.status, body
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", "ignore")
        raise XjdaoError(f"xjdao 返回 HTTP {error.code}: {body[:200]}", error.code) from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise XjdaoError(f"无法连接 xjdao：{error}") from error


def _json(body: str):
    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        raise XjdaoError("xjdao 返回内容不是 JSON") from error


def exchange_code(code: str, verifier: str) -> dict:
    c = config()
    form = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": c["client_id"],
        "client_secret": c["client_secret"],
        "code": code,
        "redirect_uri": c["redirect_uri"],
        "code_verifier": verifier,
    }).encode()
    status, body = _request(
        c["api_origin"].rstrip("/") + "/api/oauth/token",
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
    )
    data = _json(body)
    if not data.get("access_token"):
        raise XjdaoError("xjdao 换码未返回 access_token")
    return data


def userinfo(access_token: str) -> dict:
    c = config()
    status, body = _request(
        c["api_origin"].rstrip("/") + "/api/oauth/userinfo",
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
    )
    data = _json(body)
    if not data.get("sub"):
        raise XjdaoError("xjdao UserInfo 缺少 sub")
    return data


def publish_post(access_token: str, *, text: str = "", article: dict | None = None,
                 idempotency_key: str) -> dict:
    c = config()
    payload = {}
    if text:
        payload["text"] = text
    if article and article.get("url"):
        payload["article"] = {k: v for k, v in article.items() if v}
    status, body = _request(
        c["api_origin"].rstrip("/") + "/v1/posts",
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
            "Accept": "application/json",
        },
    )
    data = _json(body)
    if status not in (200, 201) or not data.get("post_url"):
        raise XjdaoError(f"发帖失败（HTTP {status}）", status)
    return data
