import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from .db import get_conn

SECRET_KEY = os.environ.get("MIRAI_SECRET_KEY", "")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)

SESSION_TTL_SECONDS = int(os.environ.get("MIRAI_SESSION_TTL", "28800"))
COOKIE_NAME = "mirai_session"


def is_sole_developer_mode() -> bool:
    """When enabled (default: true), ONLY the sole Super Admin (developer) can mutate or access the Broadcast Control Room."""
    return os.environ.get("MIRAI_SOLE_DEVELOPER_MODE", "true").lower() == "true"


def hash_password(password: str) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 210_000)
    return f"pbkdf2_sha256$210000${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_s, salt_b64, dk_b64 = stored_hash.split("$")
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iters_s))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_session_token(user_id: int, username: str, role_name: str) -> str:
    payload = {
        "uid": user_id,
        "usr": username,
        "role": role_name,
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def decode_session_token(token: str) -> dict[str, Any] | None:
    try:
        raw, sig = token.split(".", 1)
        expected_sig = hmac.new(SECRET_KEY.encode("utf-8"), raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_current_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    payload = decode_session_token(token)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")

    conn = get_conn()
    try:
        row = conn.execute(
            """SELECT u.id, u.username, u.full_name, u.email, u.is_active, r.name AS role_name, r.permissions_json
               FROM Users u JOIN Roles r ON u.role_id = r.id
               WHERE u.id = ?""",
            (payload["uid"],),
        ).fetchone()
        if not row or not row["is_active"]:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account disabled or missing")
        return dict(row)
    finally:
        conn.close()


def require_roles(*allowed_roles: str):
    def dependency(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        # Enforce Sole Developer Mode: only Super Admin can access/mutate when active
        if is_sole_developer_mode() and user["role_name"] != "Super Admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="التعديل والإضافة مقتصران حصرًا على حساب المبرمج (Super Admin).",
            )
        if user["role_name"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions for role '{user['role_name']}'",
            )
        return user
    return dependency


def log_audit(user: dict[str, Any] | None, action: str, entity_type: str, entity_id: Any = "", details: dict | None = None, ip: str = "") -> None:
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO AuditLogs (user_id, username, action, entity_type, entity_id, details_json, ip_address)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                user["id"] if user else None,
                user["username"] if user else "system",
                action,
                entity_type,
                str(entity_id),
                json.dumps(details or {}, ensure_ascii=False),
                ip,
            ),
        )
        conn.commit()
    finally:
        conn.close()
