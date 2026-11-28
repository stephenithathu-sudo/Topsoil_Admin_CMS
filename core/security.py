"""
core/security.py
────────────────
Password hashing, JWT creation/verification, and the `require_auth`
FastAPI dependency that protects all admin routes.

Generate a password hash for your .env file:
    python -c "from passlib.context import CryptContext; \
               ctx = CryptContext(schemes=['bcrypt_sha256', 'bcrypt']); \
               print(ctx.hash('your_password_here'))"
"""

from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import get_settings

settings = get_settings()

# ── Password hashing ──────────────────────────────────────────────────────────
pwd_context = CryptContext(
    schemes=["bcrypt_sha256", "bcrypt"],
    deprecated="auto",
)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except ValueError:
        # Legacy bcrypt hashes cannot verify inputs longer than 72 bytes.
        # Return a normal authentication failure; regenerate the stored hash
        # with bcrypt_sha256 to support long passwords.
        return False


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


# ── JWT ───────────────────────────────────────────────────────────────────────
def create_access_token(data: dict) -> str:
    payload = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload["exp"] = expire
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is invalid or expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── FastAPI dependency ────────────────────────────────────────────────────────
bearer_scheme = HTTPBearer()


def require_auth(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)]
) -> dict:
    """
    Protect any admin route:

        @router.post("/products")
        def create(body: ..., _: dict = Depends(require_auth)):
            ...

    Client must send:  Authorization: Bearer <jwt_token>
    Returns the decoded JWT payload {"sub": "admin@...", "role": "admin"}.
    Raises 401 if token is missing, malformed, or expired.
    """
    payload = decode_token(credentials.credentials)
    if payload.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return payload


# Alias for backwards compatibility
require_admin = require_auth


# ── Optional auth (public routes that expose extra data to the CMS) ───────────
optional_bearer_scheme = HTTPBearer(auto_error=False)


def get_optional_admin(
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials], Depends(optional_bearer_scheme)
    ] = None,
) -> Optional[dict]:
    """
    Return the admin JWT payload when a valid token is supplied, otherwise None.

    Used by routes that stay public but expose additional/admin data when the
    logged-in CMS calls them (for example ``?active_only=false`` on products).
    An invalid or expired token is treated as anonymous rather than 401 so the
    public website keeps working.
    """
    if credentials is None:
        return None
    try:
        payload = decode_token(credentials.credentials)
    except HTTPException:
        return None
    return payload if payload.get("role") == "admin" else None
