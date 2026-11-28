"""
routers/enquiries.py
─────────────────────
Customer enquiry endpoints using Supabase.

PUBLIC:
    POST /api/enquiries                → submit contact form (index.html)

ADMIN:
    GET   /api/enquiries               → list all enquiries, filterable by status
    GET   /api/enquiries/{id}          → single enquiry
    PATCH /api/enquiries/{id}/status   → move through CRM pipeline
    DELETE /api/enquiries/{id}         → delete
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from supabase import Client

from core.database import get_admin_db
from core.security import require_admin
from schemas.schemas import (
    EnquiryCreate,
    EnquiryListResponse,
    EnquiryOut,
    EnquiryStatusUpdate,
    MessageResponse,
)

router = APIRouter(prefix="/api/enquiries", tags=["Enquiries"])


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC — contact form submission
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit enquiry (public)",
    description="Called by the contact form on index.html. No auth needed.",
)
def submit_enquiry(body: EnquiryCreate, db: Client = Depends(get_admin_db)):
    # Server-side insert: the endpoint is public, but writes go through the
    # service-role client so Supabase RLS cannot block the contact form. The
    # payload is validated by EnquiryCreate, and only `status` is added here.
    payload = body.model_dump(mode="json")
    payload["status"] = "new"
    result = db.table("enquiries").insert(payload).select("id").execute()

    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to save enquiry.")

    # TODO: send email notification here using SendGrid / AWS SES / Resend.io
    # send_email_notification(body.name, body.phone, body.service)

    return MessageResponse(
        message="Enquiry received. We'll contact you within 24 hours."
    )


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN — CRM management
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "",
    response_model=EnquiryListResponse,
    summary="List enquiries (admin)",
    description="Filter by status to manage your pipeline: new → contacted → quoted → converted → closed.",
)
def list_enquiries(
    enquiry_status: Optional[str] = Query(
        None,
        alias="status",
        description="new | contacted | quoted | converted | closed",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Client = Depends(get_admin_db),
    _admin=Depends(require_admin),
):
    query = db.table("enquiries").select("*", count="exact")

    if enquiry_status:
        query = query.eq("status", enquiry_status)

    result = (
        query.order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )

    return EnquiryListResponse(
        total=result.count or 0,
        items=result.data,
    )


@router.get(
    "/{enquiry_id}",
    response_model=EnquiryOut,
    summary="Get single enquiry (admin)",
)
def get_enquiry(
    enquiry_id: int,
    db: Client = Depends(get_admin_db),
    _admin=Depends(require_admin),
):
    result = (
        db.table("enquiries").select("*").eq("id", enquiry_id).limit(1).execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Enquiry {enquiry_id} not found.")
    return result.data[0]


@router.patch(
    "/{enquiry_id}/status",
    response_model=EnquiryOut,
    summary="Update enquiry status (admin)",
    description="Move an enquiry through the CRM pipeline.",
)
def update_enquiry_status(
    enquiry_id: int,
    body: EnquiryStatusUpdate,
    db: Client = Depends(get_admin_db),
    _admin=Depends(require_admin),
):
    result = (
        db.table("enquiries")
        .update({"status": body.status})
        .eq("id", enquiry_id)
        .select("*")
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Enquiry {enquiry_id} not found.")
    return result.data[0]


@router.delete(
    "/{enquiry_id}",
    response_model=MessageResponse,
    summary="Delete enquiry (admin)",
)
def delete_enquiry(
    enquiry_id: int,
    db: Client = Depends(get_admin_db),
    _admin=Depends(require_admin),
):
    result = (
        db.table("enquiries").select("name").eq("id", enquiry_id).limit(1).execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Enquiry {enquiry_id} not found.")

    name = result.data[0]["name"]
    db.table("enquiries").delete().eq("id", enquiry_id).execute()

    return MessageResponse(message=f"Enquiry from '{name}' deleted.")
