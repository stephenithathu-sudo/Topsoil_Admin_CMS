"""
routers/dashboard.py
─────────────────────
CMS dashboard stats — all from Supabase.

GET /api/dashboard → product count, project count, enquiry counts, recent enquiries
"""

from fastapi import APIRouter, Depends
from supabase import Client

from core.database import get_admin_db
from core.security import require_admin
from schemas.schemas import DashboardStats

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get(
    "",
    response_model=DashboardStats,
    summary="Dashboard statistics (admin)",
)
def get_dashboard(
    db: Client = Depends(get_admin_db),
    _admin=Depends(require_admin),
):
    all_products = db.table("products").select("id", count="exact").execute()
    active_products = (
        db.table("products")
        .select("id", count="exact")
        .eq("is_active", True)
        .execute()
    )
    all_projects = db.table("projects").select("id", count="exact").execute()
    featured_projects = (
        db.table("projects")
        .select("id", count="exact")
        .eq("is_featured", True)
        .execute()
    )
    all_enquiries = db.table("enquiries").select("id", count="exact").execute()
    new_enquiries = (
        db.table("enquiries")
        .select("id", count="exact")
        .eq("status", "new")
        .execute()
    )
    recent = (
        db.table("enquiries")
        .select("*")
        .order("created_at", desc=True)
        .limit(5)
        .execute()
    )

    return DashboardStats(
        total_products=all_products.count or 0,
        active_products=active_products.count or 0,
        total_projects=all_projects.count or 0,
        featured_projects=featured_projects.count or 0,
        total_enquiries=all_enquiries.count or 0,
        new_enquiries=new_enquiries.count or 0,
        recent_enquiries=recent.data,
    )
