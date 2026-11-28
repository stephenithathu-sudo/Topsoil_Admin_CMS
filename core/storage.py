"""
core/storage.py
───────────────
Cloudinary image/video upload and delete helper.

Upload flow:
  1. Admin uploads a file via the CMS (multipart form POST)
  2. FastAPI reads the bytes and calls upload_image() or upload_video() here
  3. This function sends the file to Cloudinary via the SDK
  4. Cloudinary returns a secure CDN URL and a public_id
  5. FastAPI saves:
       - image_url       → the CDN URL  (stored in Supabase DB)
       - image_public_id → Cloudinary public_id  (stored in Supabase DB, used to delete later)
  6. The browser loads images/videos directly from Cloudinary CDN

Required .env vars:
    CLOUDINARY_CLOUD_NAME=your_cloud_name
    CLOUDINARY_API_KEY=your_api_key
    CLOUDINARY_API_SECRET=your_api_secret
"""

from pathlib import Path

import cloudinary
import cloudinary.uploader

from fastapi import HTTPException, UploadFile, status

from .config import get_settings

settings = get_settings()

# Configure Cloudinary once at import time
cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET,
    secure=True,
)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
MAX_IMAGE_BYTES     = 10 * 1024 * 1024   # 10 MB
MAX_VIDEO_BYTES     = 100 * 1024 * 1024  # 100 MB
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


def _is_supported_upload(
    file: UploadFile,
    allowed_types: set[str],
    allowed_extensions: set[str],
) -> bool:
    if file.content_type in allowed_types:
        return True
    return (
        file.content_type in {None, "", "application/octet-stream"}
        and Path(file.filename or "").suffix.lower() in allowed_extensions
    )


async def upload_image(file: UploadFile, folder: str = "topsoil/products") -> dict:
    """
    Upload an image to Cloudinary.
    Returns {"url": <secure_url>, "public_id": <public_id>}.
    url       → save to image_url column in Supabase DB
    public_id → save to image_public_id column in Supabase DB (for deletion)
    """
    if not _is_supported_upload(file, ALLOWED_IMAGE_TYPES, IMAGE_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{file.content_type}' not allowed. Use JPEG, PNG, WEBP or GIF.",
        )

    contents = await file.read()
    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image too large. Maximum size is 10 MB.",
        )

    try:
        result = cloudinary.uploader.upload(
            contents,
            folder=folder,
            resource_type="image",
            overwrite=False,
            unique_filename=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Cloudinary upload failed: {str(exc)}",
        )

    return {
        "url":       result["secure_url"],   # stored in image_url column
        "public_id": result["public_id"],    # stored in image_public_id column
    }


async def upload_video(file: UploadFile, folder: str = "topsoil/projects") -> dict:
    """Upload a video to Cloudinary. Returns {"url", "public_id"}."""
    if not _is_supported_upload(file, ALLOWED_VIDEO_TYPES, VIDEO_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Video type '{file.content_type}' not allowed. Use MP4, WebM or MOV.",
        )

    contents = await file.read()
    if len(contents) > MAX_VIDEO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video too large. Maximum size is 100 MB.",
        )

    try:
        result = cloudinary.uploader.upload(
            contents,
            folder=folder,
            resource_type="video",
            overwrite=False,
            unique_filename=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Cloudinary video upload failed: {str(exc)}",
        )

    return {
        "url":       result["secure_url"],
        "public_id": result["public_id"],
    }


async def delete_image(public_id: str) -> bool:
    """Delete an image from Cloudinary by public_id. Non-fatal on failure."""
    if not public_id:
        return False
    try:
        cloudinary.uploader.destroy(public_id, resource_type="image")
        return True
    except Exception:
        return False


async def delete_video(public_id: str) -> bool:
    """Delete a video from Cloudinary by public_id. Non-fatal on failure."""
    if not public_id:
        return False
    try:
        cloudinary.uploader.destroy(public_id, resource_type="video")
        return True
    except Exception:
        return False
