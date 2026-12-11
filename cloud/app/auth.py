"""Small HS256 access-token helper; Workpeg sign-in exchange is added later."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import HTTPException, Request, status

from .config import Settings


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _key(settings: Settings) -> bytes:
    return hmac.new(
        settings.visitx_secret.encode("utf-8"), b"visitx-access-v1", hashlib.sha256
    ).digest()


def issue_access_token(settings: Settings, business: str, member: str) -> str:
    now = int(time.time())
    header = _encode(b'{"alg":"HS256","typ":"JWT"}')
    payload = _encode(
        json.dumps(
            {
                "business": business,
                "member": member,
                "iat": now,
                "exp": now + 3600,
                "typ": "visitx-access",
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signed = f"{header}.{payload}".encode("ascii")
    signature = _encode(hmac.new(_key(settings), signed, hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


def read_access_token(settings: Settings, token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("token has an invalid shape")
    signed = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected = hmac.new(_key(settings), signed, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, _decode(parts[2])):
        raise ValueError("token signature is invalid")
    payload = json.loads(_decode(parts[1]).decode("utf-8"))
    if payload.get("typ") != "visitx-access" or int(payload.get("exp", 0)) <= int(time.time()):
        raise ValueError("token is expired or has the wrong type")
    return payload


def require_studio_member(request: Request) -> dict[str, str]:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="studio authentication required")
    try:
        claims = read_access_token(request.app.state.settings, authorization[7:])
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid studio token")
    member = request.app.state.database.member(claims["business"], claims["member"])
    if member is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="studio member not found")
    return {"business": member["business_id"], "member": member["id"], "role": member["role"]}
