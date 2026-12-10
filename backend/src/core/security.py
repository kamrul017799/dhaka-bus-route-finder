"""Password hashing and JWT tokens."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from src.core.config import settings


def hash_password(password: str) -> str:
    """Turn a plain password into a bcrypt hash (one-way)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Check a plain password against a stored hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: int, role: str) -> str:
    """Create a signed token that says who the user is and when it expires."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "role": role, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict:
    """Read a token. Raises jwt.InvalidTokenError if it is fake or expired."""
    return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])