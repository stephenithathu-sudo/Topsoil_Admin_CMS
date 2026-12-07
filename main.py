"""
main.py
────────
FastAPI application entry point.

Start the server:
    uvicorn main:app --reload --port 8000

API docs:
    http://localhost:8000/docs     ← Swagger UI (test all endpoints here)
    http://localhost:8000/redoc    ← ReDoc reference
"""

from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.config import get_settings

# Routers
from routers import auth, products, projects, enquiries, dashboard

settings = get_settings()
logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CMS_HTML = Path(__file__).resolve().parent / "cms final.html"
WEBSITE_PUBLIC = PROJECT_ROOT / "topsoil-website" / "topsoil-website" / "public"


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"\nStarting {settings.APP_NAME} v{settings.APP_VERSION}")
    yield
    print("Server shutting down.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## Topsoil Paving CMS — API

Backend for the Topsoil Paving, Engineering & Construction website.
FastAPI + **Supabase client API** (database) + **Cloudinary** (images/videos).

---

### Architecture
- **Cloudinary** stores all images and videos (binary files)
- **Supabase** stores only metadata: image URLs, timestamps, product/project/enquiry data
- When an admin uploads an image → FastAPI → Cloudinary → returns CDN URL → saved in Supabase

---

### Authentication
Protected endpoints require a Bearer token.

1. `POST /api/auth/login` → get `access_token`
2. Click **Authorize 🔒** → enter `Bearer <your_token>`

---

### Public endpoints (no token needed)
| Method | Endpoint | Used by |
|--------|----------|---------|
| GET | `/api/products` | public website product catalogue |
| GET | `/api/projects` | public website project portfolio |
| GET | `/api/projects/featured` | homepage |
| POST | `/api/enquiries` | contact form |
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(products.router)
app.include_router(projects.router)
app.include_router(enquiries.router)
app.include_router(dashboard.router)


@app.get("/admin", include_in_schema=False)
@app.get("/admin/", include_in_schema=False)
@app.get("/admin/index.html", include_in_schema=False)
def admin():
    return FileResponse(CMS_HTML)


@app.get("/health", tags=["Health"])
def health():
    """Health check — returns 200 OK."""
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@app.exception_handler(Exception)
async def global_error_handler(request, exc):
    logger.exception(
        "Unhandled error while handling %s %s",
        request.method,
        request.url.path,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred. Please try again."},
    )


if WEBSITE_PUBLIC.is_dir():
    app.mount("/", StaticFiles(directory=WEBSITE_PUBLIC, html=True), name="website")
else:
    logger.warning("Website directory %s not found; public site not mounted", WEBSITE_PUBLIC)
