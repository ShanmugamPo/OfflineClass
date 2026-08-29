"""FastAPI application entrypoint.

Long-running work (video download, transcription, rendering, etc.) must
never run inline in a request handler — dispatch it to Celery
(see app/workers/celery_app.py) and return a job id immediately.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.exceptions import register_exception_handlers

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Turns long-form YouTube videos into auto-generated short-form clips.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Liveness/readiness probe."""

    return {"status": "healthy", "service": settings.APP_NAME}


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
# Each domain router is added under app.routers and mounted here with the
# /api/v1 prefix. Keep this list in sync with backend/app/routers/__init__.py.
#
# admin and analytics routers are post-MVP and not yet implemented.

from app.routers import (  # noqa: E402
    auth_router,
    billing_router,
    clips_router,
    renders_router,
    videos,
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(videos.router, prefix="/api/v1")
app.include_router(clips_router, prefix="/api/v1")
app.include_router(renders_router, prefix="/api/v1")
app.include_router(billing_router, prefix="/api/v1")

logger.info("%s API initialized (env=%s)", settings.APP_NAME, settings.ENVIRONMENT)
