from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.auth.tokens import TokenError, create_access_token, decode_access_token
from app.config import settings


def test_create_and_decode_valid_token(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    token, expires_at = create_access_token(user_id="user-1", tenant_id="tenant-1", expires_minutes=5)
    payload = decode_access_token(token)
    assert payload["sub"] == "user-1"
    assert payload["tenant_id"] == "tenant-1"
    assert expires_at > datetime.now(timezone.utc)


def test_expired_token_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    token, _ = create_access_token(user_id="user-1", tenant_id="tenant-1", expires_minutes=-1)
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_invalid_signature_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    token, _ = create_access_token(user_id="user-1", tenant_id="tenant-1")
    monkeypatch.setattr(settings, "jwt_secret", "different-secret-key-32chars-minimum!!")
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_malformed_token_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    with pytest.raises(TokenError):
        decode_access_token("not.a.jwt")


def test_missing_claims_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"sub": "user-1", "iat": now, "exp": now + timedelta(minutes=5)},
        settings.require_jwt_secret(),
        algorithm="HS256",
    )
    with pytest.raises(TokenError):
        decode_access_token(token)


def test_unsupported_algorithm_rejected(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "jwt_secret", "unit-test-secret-key-32chars-minimum")
    monkeypatch.setattr(settings, "app_env", "test")
    now = datetime.now(timezone.utc)
    # Craft HS384 token while config expects HS256.
    token = jwt.encode(
        {
            "sub": "user-1",
            "tenant_id": "tenant-1",
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "typ": "access",
        },
        settings.require_jwt_secret(),
        algorithm="HS384",
    )
    with pytest.raises(TokenError):
        decode_access_token(token)
