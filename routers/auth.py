"""
routers/auth.py
───────────────
Authentication endpoints. No database queries needed here —
credentials come from .env, tokens are pure JWT.

POST /api/auth/login   → validate credentials → return JWT
POST /api/auth/logout  → client deletes its token (JWT is stateless)
GET  /api/auth/me      → decode token → return admin info
"""

import hmac
from fastapi import APIRouter, Depends, HTTPException, status

from core.config import get_settings
from core.security import verify_password, create_access_token, require_admin
from schemas.schemas import LoginRequest, TokenResponse, MessageResponse

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Admin login",
)
def login(body: LoginRequest):
    """
    Step 1: Check email matches ADMIN_EMAIL in .env
    Step 2: Verify password against ADMIN_PASSWORD_HASH in .env
    Step 3: Return a signed JWT token

    The client stores this token and sends it as:
        Authorization: Bearer <token>
    on every protected request.
    """
    # Constant-time comparison prevents timing attacks
    email_match = hmac.compare_digest(
        body.email.lower().encode(),
        settings.ADMIN_EMAIL.lower().encode(),
    )
    password_valid = verify_password(body.password, settings.ADMIN_PASSWORD_HASH)

    # Return the SAME error for wrong email and wrong password
    # so an attacker can't tell which one failed
    if not email_match or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token({"sub": body.email, "role": "admin"})

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Admin logout",
)
def logout(_admin=Depends(require_admin)):
    # JWT is stateless — the client just deletes its stored token.
    # For stricter security later: add token to a Redis blocklist here.
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", summary="Get current admin info")
def get_me(admin: dict = Depends(require_admin)):
    """Verify the token is still valid and return basic admin info."""
    return {"email": admin.get("sub"), "role": admin.get("role")}
