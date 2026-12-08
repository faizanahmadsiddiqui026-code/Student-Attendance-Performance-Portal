"""Password hashing and JWT session tokens (NFR-4, NFR-5)."""
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from . import config

# Tokens revoked by logout (FR-2). In-memory is enough for a single server process.
REVOKED_TOKENS = set()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_token(user_id: int, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + timedelta(minutes=config.SESSION_TIMEOUT_MINUTES),
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.ALGORITHM)


def decode_token(token: str) -> dict:
    """Raises jwt.PyJWTError if the token is invalid, expired or revoked."""
    payload = jwt.decode(token, config.SECRET_KEY, algorithms=[config.ALGORITHM])
    if payload.get("jti") in REVOKED_TOKENS:
        raise jwt.InvalidTokenError("token revoked")
    return payload
