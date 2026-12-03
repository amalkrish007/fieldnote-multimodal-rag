from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.config import settings


class TokenError(Exception):
    """Raised when a JWT cannot be validated."""


def create_access_token(
    *,
    user_id: str,
    tenant_id: str,
    expires_minutes: int | None = None,
) -> tuple[str, datetime]:
    secret = settings.require_jwt_secret()
    algorithm = settings.jwt_algorithm
    if algorithm != "HS256":
        raise TokenError(f"Unsupported JWT algorithm configured: {algorithm}")

    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    payload = {
        "sub": user_id,
        "tenant_id": tenant_id,
        "iat": int(now.timestamp()),
        "exp": expire,
        "typ": "access",
    }
    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token, expire


def decode_access_token(token: str) -> dict[str, Any]:
    secret = settings.require_jwt_secret()
    algorithm = settings.jwt_algorithm
    if algorithm != "HS256":
        raise TokenError(f"Unsupported JWT algorithm configured: {algorithm}")

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={
                "require": ["sub", "exp", "iat", "tenant_id"],
                "verify_signature": True,
                "verify_exp": True,
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("Token has expired") from exc
    except jwt.InvalidAlgorithmError as exc:
        raise TokenError("Unsupported token algorithm") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenError("Invalid token") from exc

    if payload.get("typ") not in {None, "access"}:
        raise TokenError("Invalid token type")
    if not payload.get("sub") or not payload.get("tenant_id"):
        raise TokenError("Token missing required claims")
    return payload
