"""Password/PIN hashing and signed session-cookie helpers."""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings

COOKIE_NAME = "forwardtrace_session"
SESSION_HOURS = 12


def hash_secret(secret: str) -> str:
    encoded = secret.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("Password or PIN must be at most 72 UTF-8 bytes.")
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("ascii")


def verify_secret(secret: str, secret_hash: str) -> bool:
    encoded = secret.encode("utf-8")
    if len(encoded) > 72:
        return False
    try:
        return bcrypt.checkpw(encoded, secret_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def create_session_token(user_id: str, college_id: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    return jwt.encode(
        {"sub": user_id, "college_id": college_id, "exp": expires},
        settings.secret_key,
        algorithm="HS256",
    )


def decode_session_token(token: str) -> dict[str, object]:
    return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
