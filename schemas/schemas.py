"""
schemas/schemas.py
──────────────────
Pydantic v2 schemas — request validation and response serialisation.

Convention:
    <Model>Create  → POST body (create new record)
    <Model>Update  → PUT/PATCH body (all fields optional)
    <Model>Out     → API response (safe, never leaks secrets)
"""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, model_validator, field_validator


# ═════════════════════════════════════════════════════════════════════════════
# AUTH
# ═════════════════════════════════════════════════════════════════════════════

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int   # seconds until token expires


# ═════════════════════════════════════════════════════════════════════════════
# PRODUCT
# ═════════════════════════════════════════════════════════════════════════════

ProductCategory = Literal["blocks", "kerb", "services", "other"]


class ProductCreate(BaseModel):
    name:         str              = Field(min_length=2, max_length=120, examples=["Kerb Stones"])
    category:     ProductCategory
    tag:          Optional[str]    = Field(None, max_length=60,  examples=["Kerb Products"])
    description:  Optional[str]    = None
    measurement:  Optional[str]    = Field(None, max_length=80,  examples=["Per m²"])
    price:        Optional[str]    = Field(None, max_length=80,  examples=["From KES 1,500/m²"])
    price_value:  Optional[Decimal] = Field(None, ge=0)
    emoji:        Optional[str]    = Field(None, max_length=10,  examples=["🏗️"])
    is_active:    bool             = True
    sort_order:   int              = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    name:         Optional[str]            = Field(None, min_length=2, max_length=120)
    category:     Optional[ProductCategory] = None
    tag:          Optional[str]            = Field(None, max_length=60)
    description:  Optional[str]            = None
    measurement:  Optional[str]            = Field(None, max_length=80)
    price:        Optional[str]            = Field(None, max_length=80)
    price_value:  Optional[Decimal]        = Field(None, ge=0)
    emoji:        Optional[str]            = Field(None, max_length=10)
    is_active:    Optional[bool]           = None
    sort_order:   Optional[int]            = Field(None, ge=0)


class ProductOut(BaseModel):
    id:           int
    name:         str
    category:     Optional[str] = None
    tag:          Optional[str] = None
    description:  Optional[str] = None
    measurement:  Optional[str] = None
    price:        Optional[str] = None
    price_value:  Optional[Decimal] = None
    emoji:        Optional[str] = None
    image_url:    Optional[str] = None        # Cloudinary CDN URL
    image_public_id: Optional[str] = None     # Cloudinary public_id (for CMS display)
    is_active:    bool = False
    sort_order:   int = 0
    created_at:   datetime
    updated_at:   datetime

    @field_validator('*', mode='before')
    @classmethod
    def coerce_pg_arrays(cls, v):
        """Convert PostgreSQL {a,b,c} array strings to Python lists."""
        if isinstance(v, str) and v.startswith('{') and v.endswith('}'):
            return [i.strip().strip('"') for i in v[1:-1].split(',') if i.strip()]
        return v

    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    total: int
    items: list[ProductOut]


class SortOrderUpdate(BaseModel):
    items: list[dict]


# ═════════════════════════════════════════════════════════════════════════════
# PROJECT
# ═════════════════════════════════════════════════════════════════════════════

class ProjectCreate(BaseModel):
    title:        str              = Field(min_length=2, max_length=150, examples=["Karen Driveway"])
    project_type: Optional[str]   = Field(None, max_length=80,  examples=["Driveway Paving"])
    location:     Optional[str]   = Field(None, max_length=120, examples=["Karen, Nairobi"])
    description:  Optional[str]   = None
    video_url:    Optional[str]   = Field(None, examples=["https://www.youtube.com/embed/abc123"])
    is_featured:  bool            = False
    completed_at: Optional[datetime] = None


class ProjectUpdate(BaseModel):
    title:        Optional[str]   = Field(None, min_length=2, max_length=150)
    project_type: Optional[str]   = Field(None, max_length=80)
    location:     Optional[str]   = Field(None, max_length=120)
    description:  Optional[str]   = None
    video_url:    Optional[str]   = None
    is_featured:  Optional[bool]  = None
    completed_at: Optional[datetime] = None


class ProjectOut(BaseModel):
    id:           int
    title:        str
    project_type: Optional[str] = None
    location:     Optional[str] = None
    description:  Optional[str] = None
    image_url:    Optional[str] = None       # Cloudinary CDN URL
    image_public_id: Optional[str] = None    # Cloudinary public_id
    video_url:    Optional[str] = None
    is_featured:  bool
    completed_at: Optional[datetime] = None
    created_at:   datetime
    updated_at:   Optional[datetime] = None

    model_config = {"from_attributes": True}


class ProjectListResponse(BaseModel):
    total: int
    items: list[ProjectOut]


# ═════════════════════════════════════════════════════════════════════════════
# ENQUIRY
# ═════════════════════════════════════════════════════════════════════════════

EnquiryStatus = Literal["new", "contacted", "quoted", "converted", "closed"]


class EnquiryCreate(BaseModel):
    """Submitted from the public contact form on index.html."""
    name:     str            = Field(min_length=2, max_length=120)
    phone:    Optional[str]  = Field(None, max_length=30)
    email:    Optional[EmailStr] = None
    service:  Optional[str]  = Field(None, max_length=120)
    location: Optional[str]  = Field(None, max_length=120)
    message:  Optional[str]  = None

    @model_validator(mode="after")
    def require_phone_or_email(self):
        if not self.phone and not self.email:
            raise ValueError("Please provide at least a phone number or email address.")
        return self


class EnquiryStatusUpdate(BaseModel):
    status: EnquiryStatus


class EnquiryOut(BaseModel):
    id:         int
    name:       str
    phone:      Optional[str] = None
    email:      Optional[str] = None
    service:    Optional[str] = None
    location:   Optional[str] = None
    message:    Optional[str] = None
    status:     str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EnquiryListResponse(BaseModel):
    total: int
    items: list[EnquiryOut]


# ═════════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ═════════════════════════════════════════════════════════════════════════════

class DashboardStats(BaseModel):
    total_products:    int
    active_products:   int
    total_projects:    int
    featured_projects: int
    total_enquiries:   int
    new_enquiries:     int
    recent_enquiries:  list[EnquiryOut]


# ═════════════════════════════════════════════════════════════════════════════
# GENERIC
# ═════════════════════════════════════════════════════════════════════════════

class MessageResponse(BaseModel):
    message: str


class UploadResponse(BaseModel):
    """
    Returned after a successful Cloudinary upload.
    Both values are saved to Supabase as metadata.
    """
    url:       str   # Cloudinary secure CDN URL → saved to image_url column
    public_id: str   # Cloudinary public_id     → saved to image_public_id column
