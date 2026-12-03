from __future__ import annotations

from app.auth.passwords import hash_password, verify_password


def test_hash_and_verify_password():
    hashed = hash_password("CorrectHorseBattery1")
    assert hashed != "CorrectHorseBattery1"
    assert hashed.startswith("$argon2")
    assert verify_password("CorrectHorseBattery1", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_invalid_hash_is_rejected_safely():
    assert verify_password("anything", "not-a-valid-hash") is False
    assert verify_password("", "x") is False
