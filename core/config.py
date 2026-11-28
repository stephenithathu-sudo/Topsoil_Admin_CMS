"""
core/config.py
──────────────
All configuration loaded from .env via pydantic-settings.
NEVER hardcode credentials — only in .env (never committed to Git).

WHERE TO FIND EACH VALUE
─────────────────────────
  SUPABASE_URL and SUPABASE_*_KEY:
    supabase.com → project → Settings → API

  CLOUDINARY_*:
    cloudinary.com → Dashboard
    CLOUDINARY_CLOUD_NAME  = Cloud name (top-left of dashboard)
    CLOUDINARY_API_KEY     = API Key
    CLOUDINARY_API_SECRET  = API Secret

  JWT_SECRET:
    python -c "import secrets; print(secrets.token_hex(32))"

  ADMIN_PASSWORD_HASH:
    python -c "
        from passlib.context import CryptContext
        c = CryptContext(schemes=['bcrypt_sha256', 'bcrypt'])
        print(c.hash('your_password_here'))
    "
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # ── App ───────────────────────────────────────────────────────────────────
    APP_NAME: str = "Topsoil Paving CMS"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"

    # ── Supabase database API ─────────────────────────────────────────────────
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_KEY: str

    # ── Cloudinary — image and video file storage ─────────────────────────────
    # Cloudinary stores binary files; Supabase stores their URLs and public IDs.
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY:    str
    CLOUDINARY_API_SECRET: str

    # ── Admin credentials (single admin — no users table) ─────────────────────
    ADMIN_EMAIL:         str
    ADMIN_PASSWORD_HASH: str   # Passlib bcrypt_sha256 hash — see command above

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_SECRET:    str         # long random hex — see generation command above
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080   # 7 days

    # ── CORS ──────────────────────────────────────────────────────────────────
    # Comma-separated frontend origins allowed to call this API
    ALLOWED_ORIGINS: str = "http://localhost:5500,http://127.0.0.1:5500"

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Cached singleton — .env is read only once per process."""
    return Settings()


settings = get_settings()
