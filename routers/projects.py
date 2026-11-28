"""
routers/projects.py
────────────────────
Project portfolio endpoints with Cloudinary image storage.

Upload flow:
  Admin POSTs image → FastAPI → Cloudinary SDK → Cloudinary returns URL + public_id
  → FastAPI saves image_url (CDN URL) and image_public_id to Supabase DB

PUBLIC:
    GET  /api/projects            → all projects
    GET  /api/projects/featured   → featured projects (homepage carousel)
    GET  /api/projects/{id}       → single project

ADMIN:
    POST   /api/projects                → create project
    POST   /api/projects/{id}/image     → upload project photo via Cloudinary
    POST   /api/projects/{id}/video     → upload project video via Cloudinary
    PUT    /api/projects/{id}           → update project
    DELETE /api/projects/{id}           → delete project + Cloudinary media
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from supabase import Client

from core.database import get_admin_db
from core.security import require_auth
from core.storage import upload_image, upload_video, delete_image, delete_video
from schemas.schemas import (
    ProjectCreate, ProjectUpdate, ProjectOut,
    ProjectListResponse, UploadResponse, MessageResponse,
)

router = APIRouter(prefix="/api/projects", tags=["Projects"])


# ─────────────────────────────────────────────────────────────────────────────
# PUBLIC ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.get("", response_model=ProjectListResponse, summary="List all projects")
def list_projects(
    project_type: Optional[str] = Query(None),
    db: Client = Depends(get_admin_db),
):
    query = db.table("projects").select("*", count="exact")
    if project_type:
        query = query.eq("project_type", project_type)
    result = (
        query.order("completed_at", desc=True, nullsfirst=True)
        .order("created_at", desc=True)
        .execute()
    )
    return ProjectListResponse(total=result.count or 0, items=result.data)


@router.get("/featured", response_model=list[ProjectOut], summary="Featured projects")
def list_featured(db: Client = Depends(get_admin_db)):
    result = (
        db.table("projects")
        .select("*")
        .eq("is_featured", True)
        .order("created_at", desc=True)
        .limit(6)
        .execute()
    )
    return result.data


@router.get("/{project_id}", response_model=ProjectOut, summary="Get single project")
def get_project(project_id: int, db: Client = Depends(get_admin_db)):
    result = (
        db.table("projects").select("*").eq("id", project_id).limit(1).execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    return result.data[0]


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED,
             summary="Create project")
def create_project(
    body: ProjectCreate,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("projects")
        .insert(body.model_dump(mode="json"))
        .select("*")
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create project.")
    return result.data[0]


@router.post(
    "/{project_id}/image",
    response_model=UploadResponse,
    summary="Upload project image to Cloudinary",
    description=(
        "Uploads project photo to Cloudinary. "
        "Cloudinary CDN URL and public_id are saved to Supabase as metadata."
    ),
)
async def upload_project_image(
    project_id: int,
    file: UploadFile = File(...),
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    existing = (
        db.table("projects")
        .select("image_public_id")
        .eq("id", project_id)
        .limit(1)
        .execute()
    )
    if not existing.data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    project = existing.data[0]

    # Upload to Cloudinary
    result = await upload_image(file=file, folder="topsoil/projects")

    db.table("projects").update({
        "image_url": result["url"],
        "image_public_id": result["public_id"],
    }).eq("id", project_id).execute()

    if project.get("image_public_id"):
        await delete_image(project["image_public_id"])

    return UploadResponse(**result)


@router.post(
    "/{project_id}/video",
    response_model=UploadResponse,
    summary="Upload project video to Cloudinary",
    description=(
        "Uploads project video (MP4/WebM/MOV, max 100 MB) to Cloudinary. "
        "Returns CDN URL saved to Supabase as video_url metadata."
    ),
)
async def upload_project_video(
    project_id: int,
    file: UploadFile = File(...),
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    existing = (
        db.table("projects").select("id,video_public_id").eq("id", project_id).limit(1).execute()
    )
    if not existing.data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    project = existing.data[0]

    result = await upload_video(file=file, folder="topsoil/projects")

    db.table("projects").update({
        "video_url": result["url"],
        "video_public_id": result["public_id"],
    }).eq("id", project_id).execute()

    if project.get("video_public_id"):
        await delete_video(project["video_public_id"])

    return UploadResponse(**result)


@router.put("/{project_id}", response_model=ProjectOut, summary="Update project")
def update_project(
    project_id: int,
    body: ProjectUpdate,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("projects")
        .update(body.model_dump(exclude_unset=True, mode="json"))
        .eq("id", project_id)
        .select("*")
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    return result.data[0]


@router.delete("/{project_id}", response_model=MessageResponse, summary="Delete project")
async def delete_project(
    project_id: int,
    db: Client = Depends(get_admin_db),
    _: dict = Depends(require_auth),
):
    result = (
        db.table("projects").select("*").eq("id", project_id).limit(1).execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail=f"Project {project_id} not found.")
    project = result.data[0]
    title = project["title"]
    if project.get("image_public_id"):
        await delete_image(project["image_public_id"])
    if project.get("video_public_id"):
        await delete_video(project["video_public_id"])
    db.table("projects").delete().eq("id", project_id).execute()
    return MessageResponse(message=f"Project '{title}' deleted.")
