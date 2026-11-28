"""
routers/products.py
────────────────────
Product CRUD endpoints with Cloudinary image storage.

Upload flow:
  Admin POSTs image → FastAPI → Cloudinary SDK → Cloudinary returns URL + public_id
  → FastAPI saves image_url (CDN URL) and image_public_id to Supabase DB

PUBLIC (no auth):
    GET  /api/products           → list active products (used by index.html)
    GET  /api/products/{id}      → single product

ADMIN (Bearer token required):
    POST   /api/products                  → create product
    POST   /api/products/{id}/image       → upload/replace image via Cloudinary
    PUT    /api/products/{id}             → update product fields
    DELETE /api/products/{id}             → delete product + remove from Cloudinary
    PATCH  /api/products/reorder          → bulk sort_order update
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from supabase import Client

from core.database import get_admin_db
from core.security import require_auth, get_optional_admin
from core.storage import upload_image, delete_image
from schemas.schemas import (
    ProductCreate, ProductUpdate, ProductOut,
    ProductListResponse, SortOrderUpdate,
    UploadResponse, MessageResponse,
)

router = APIRouter(prefix="/api/products", tags=["Products"])


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────
@router.get("")
def list_products(
    category: Optional[str] = Query(None, description="blocks | kerb | services | other"),
    active_only: bool = Query(
        True,
        description="Set false (admin token only) to include inactive products",
    ),
    db: Client = Depends(get_admin_db),
    admin: Optional[dict] = Depends(get_optional_admin),
):
    # Anonymous visitors can only ever see active products. The CMS sends its
    # Bearer token, so it is allowed to request the full list for management.
    if admin is None:
        active_only = True

    query = db.table("products").select("*", count="exact")
    if active_only:
        query = query.eq("is_active", True)
    if category:
        query = query.eq("category", category)
    result = query.order("sort_order").order("created_at").execute()
    return ProductListResponse(total=result.count or 0, items=result.data)


@router.get("/{product_id}", response_model=ProductOut, summary="Get single product")
def get_product(
    product_id: int,
    db: Client = Depends(get_admin_db),
    admin: Optional[dict] = Depends(get_optional_admin),
):
    result = (
        db.table("products").select("*").eq("id", product_id).limit(1).execute()
    )
    # Hide inactive products from anonymous visitors (the CMS can still see them).
    if not result.data or (
        admin is None and not result.data[0].get("is_active", True)
    ):
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    return result.data[0]


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED,
             summary="Create product")
def create_product(
    body: ProductCreate,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("products")
        .insert(body.model_dump(mode="json",exclude_none=True))
        .select("*")
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create product.")
    return result.data[0]


@router.post(
    "/{product_id}/image",
    response_model=UploadResponse,
    summary="Upload product image to Cloudinary",
    description=(
        "Uploads an image (JPEG/PNG/WEBP/GIF, max 10 MB) to Cloudinary. "
        "Cloudinary returns a CDN URL and public_id. "
        "Both are saved to the Supabase database as metadata. "
        "The old Cloudinary image is deleted automatically if one exists."
    ),
)
async def upload_product_image(
    product_id: int,
    file: UploadFile = File(..., description="Image file — JPEG, PNG, WEBP or GIF, max 10 MB"),
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("products")
        .select("image_public_id")
        .eq("id", product_id)
        .limit(1)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    product = result.data[0]

    # Upload new image to Cloudinary
    result = await upload_image(file=file, folder="topsoil/products")

    # Save the Cloudinary URL and public_id through the Supabase API.
  # Fixed order
    if product.get("image_public_id"):
     await delete_image(product["image_public_id"])   # delete old first
    db.table("products").update({
    "image_url": result["url"],
    "image_public_id": result["public_id"],
    }).eq("id", product_id).execute()                    # then save new

    return UploadResponse(**result)

@router.put("/{product_id}", response_model=ProductOut, summary="Update product")
def update_product(
    product_id: int,
    body: ProductUpdate,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("products")
        .update(body.model_dump(exclude_unset=True, mode="json"))
        .eq("id", product_id)
        .select("*")
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    return result.data[0]

@router.delete("/{product_id}", response_model=MessageResponse, summary="Delete product")
async def delete_product(
    product_id: int,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("products").select("*").eq("id", product_id).limit(1).execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Product {product_id} not found.")
    product = result.data[0]
    name = product["name"]
    # Remove image from Cloudinary
    if product.get("image_public_id"):
        await delete_image(product["image_public_id"])
    db.table("products").delete().eq("id", product_id).execute()
    return MessageResponse(message=f"Product '{name}' deleted.")


@router.patch("/reorder", response_model=MessageResponse, summary="Reorder products")
def reorder_products(
    body: SortOrderUpdate,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    updated = 0
    for item in body.items:
        result = (
            db.table("products")
            .update({"sort_order": item.get("sort_order", 0)})
            .eq("id", item.get("id"))
            .select("id")
            .execute()
        )
        updated += len(result.data)
    return MessageResponse(message=f"Updated sort order for {updated} products.")
