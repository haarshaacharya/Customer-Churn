from __future__ import annotations

import hashlib
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from backend.app.core.config import get_settings

_REVOKED_TOKENS_LOCK = threading.Lock()
_REVOKED_TOKENS: dict[str, datetime] = {}


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against its stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _cleanup_expired_revocations() -> None:
    now = datetime.now(timezone.utc)
    expired = [jti for jti, exp in _REVOKED_TOKENS.items() if exp <= now]
    for jti in expired:
        _REVOKED_TOKENS.pop(jti, None)


def revoke_token(jti: str, expires_at: datetime | None = None) -> None:
    if not jti:
        return
    with _REVOKED_TOKENS_LOCK:
        _cleanup_expired_revocations()
        _REVOKED_TOKENS[jti] = expires_at or (datetime.now(timezone.utc) + timedelta(days=7))


def is_token_revoked(jti: str) -> bool:
    if not jti:
        return True
    with _REVOKED_TOKENS_LOCK:
        _cleanup_expired_revocations()
        return jti in _REVOKED_TOKENS


def _password_fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:16]


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: str,
    company_id: str | None,
) -> tuple[str, int]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    exp = now + expires_delta
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "role": role,
        "company_id": company_id,
        "type": "access",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds())


def create_refresh_token(*, user_id: str, role: str, company_id: str | None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=settings.refresh_token_expire_days)
    payload: dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "company_id": company_id,
        "type": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_password_reset_token(*, user_id: str, email: str, password_hash: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.reset_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "pfp": _password_fingerprint(password_hash),
        "type": "password_reset",
        "jti": uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def verify_password_fingerprint(token_payload: dict[str, Any], password_hash: str) -> bool:
    return token_payload.get("pfp") == _password_fingerprint(password_hash)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    jti = payload.get("jti")
    if not jti or is_token_revoked(jti):
        raise jwt.InvalidTokenError("Token has been revoked")
    return payload
