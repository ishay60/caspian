"""Authentication service — password hashing, JWT tokens, register/login."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from datetime import datetime, timezone, timedelta

import bcrypt
import jwt

from caspian.auth.models import UserDocument
from caspian.auth.repository import UserRepository, normalize_email

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

JWT_SECRET = os.getenv("CASPIAN_JWT_SECRET", "")
if not JWT_SECRET:
    # On Fly (FLY_APP_NAME is set) a missing secret would mean forgeable tokens.
    if os.getenv("FLY_APP_NAME"):
        raise RuntimeError("CASPIAN_JWT_SECRET must be set in production")
    JWT_SECRET = "caspian-dev-secret"


def _volume_key(path: Path) -> str:
    """A random signing key kept on the Fly volume, made on first start.

    Until 2026-12-14 a path-traversal hole could read the server's environment
    (CASPIAN_JWT_SECRET) and the volume. This file is new (made after the fix,
    PR 229/230), so nobody could have read it; mixing it into the signing key
    means a token made with the old secret alone no longer opens any account.
    Everyone signs in once more. Losing the volume also only signs people out.
    """
    try:
        return path.read_text().strip()
    except FileNotFoundError:
        path.parent.mkdir(parents=True, exist_ok=True)
        key = secrets.token_hex(32)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(key)
        return key


if os.getenv("FLY_APP_NAME"):
    JWT_SECRET = JWT_SECRET + ":" + _volume_key(Path(".data") / "auth" / "jwt-key-2026-12-14")

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRY_DAYS = 7


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------


def create_token(user_id: str, email: str, tier: str) -> str:
    """Create a signed JWT access token (7-day expiry)."""
    payload = {
        "sub": user_id,
        "email": email,
        "tier": tier,
        "exp": datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRY_DAYS),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and verify a JWT token.

    Returns the payload dict on success.
    Raises ``jwt.ExpiredSignatureError`` or ``jwt.InvalidTokenError`` on failure.
    """
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


# ---------------------------------------------------------------------------
# High-level auth operations
# ---------------------------------------------------------------------------


async def register(
    email: str,
    password: str,
    display_name: str,
    repo: UserRepository,
) -> UserDocument:
    """Register a new user.

    Raises ``ValueError`` if the email is already taken.
    """
    email = normalize_email(email)
    existing = await repo.get_by_email(email)
    if existing is not None:
        raise ValueError("A user with this email already exists")

    user = UserDocument(
        id=repo.generate_id(),
        email=email,
        display_name=display_name,
        password_hash=hash_password(password),
    )
    return await repo.save(user)


async def login(
    email: str,
    password: str,
    repo: UserRepository,
) -> tuple[UserDocument, str]:
    """Authenticate a user and return (user, token).

    Raises ``ValueError`` on invalid credentials.
    """
    user = await repo.get_by_email(email)
    if user is None:
        raise ValueError("Invalid email or password")

    if not verify_password(password, user.password_hash):
        raise ValueError("Invalid email or password")

    token = create_token(user.id, user.email, user.tier)
    return user, token
