"""
models/models.py
────────────────
SQLAlchemy ORM models mapped to Supabase PostgreSQL tables.

Storage architecture:
  - Files (images/videos) are stored in CLOUDINARY
  - Supabase stores ONLY metadata:
      image_url       → Cloudinary CDN URL (served to browsers)
      image_public_id → Cloudinary public_id (needed to delete the file later)
      created_at      → timestamp when record was created
      updated_at      → timestamp when record was last changed

NOTE: String/VARCHAR columns are used instead of SQLAlchemy Enum types.
Supabase SQL editor creates VARCHAR columns; SQLAlchemy Enum would create
a PostgreSQL ENUM type that conflicts. Valid values are enforced in schemas.py.

First-time database setup:
    python -c "from core.database import engine, Base; from models.models import *; Base.metadata.create_all(engine)"

After model changes, use Alembic:
    alembic revision --autogenerate -m "describe change"
    alembic upgrade head
"""

from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Integer, Numeric, String, Text
from core.database import Base


def _now():
    return datetime.now(timezone.utc)


# ─────────────────────────────────────────────────────────────────────────────
# PRODUCT
# ─────────────────────────────────────────────────────────────────────────────
class Product(Base):
    __tablename__ = "products"

    id              = Column(Integer, primary_key=True, index=True)

    # Content
    name            = Column(String(120), nullable=False)
    category        = Column(String(60),  nullable=False, index=True)  # blocks|kerb|services|other
    tag             = Column(String(60))         # e.g. "Paving Blocks"
    description     = Column(Text)
    measurement     = Column(String(80))         # e.g. "Per m²"
    price           = Column(String(80))         # e.g. "From KES 1,500/m²"
    price_value     = Column(Numeric(10, 2))     # numeric for sorting
    emoji           = Column(String(10))         # fallback icon

    # Cloudinary metadata (Supabase stores only these, not the actual file)
    image_url       = Column(Text)               # Cloudinary CDN URL → shown in browser
    image_public_id = Column(String(200))        # Cloudinary public_id → for deletion

    # Display control
    is_active       = Column(Boolean, default=True, nullable=False)
    sort_order      = Column(Integer, default=0)

    # Timestamps stored in Supabase as metadata
    created_at      = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at      = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


# ─────────────────────────────────────────────────────────────────────────────
# PROJECT
# ─────────────────────────────────────────────────────────────────────────────
class Project(Base):
    __tablename__ = "projects"

    id              = Column(Integer, primary_key=True, index=True)

    # Content
    title           = Column(String(150), nullable=False)
    project_type    = Column(String(80))          # e.g. "Road Construction"
    location        = Column(String(120))         # e.g. "Karen, Nairobi"
    description     = Column(Text)
    completed_at    = Column(DateTime(timezone=True))

    # Cloudinary metadata (Supabase stores only URL + public_id, not the file)
    image_url       = Column(Text)               # Cloudinary image CDN URL
    image_public_id = Column(String(200))        # Cloudinary image public_id
    video_url       = Column(Text)               # Cloudinary video CDN URL (or YouTube embed)
    video_public_id = Column(String(200))        # Cloudinary video public_id (for deletion)

    # Flags
    is_featured     = Column(Boolean, default=False)

    # Timestamps stored in Supabase as metadata
    created_at      = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at      = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)


# ─────────────────────────────────────────────────────────────────────────────
# ENQUIRY
# ─────────────────────────────────────────────────────────────────────────────
class Enquiry(Base):
    __tablename__ = "enquiries"

    id          = Column(Integer, primary_key=True, index=True)

    name        = Column(String(120), nullable=False)
    phone       = Column(String(30))
    email       = Column(String(120))
    service     = Column(String(120))
    location    = Column(String(120))
    message     = Column(Text)

    # CRM status: new|contacted|quoted|converted|closed (validated in schemas.py)
    status      = Column(String(20), default="new", nullable=False, index=True)

    # Timestamps stored in Supabase as metadata
    created_at  = Column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at  = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)
