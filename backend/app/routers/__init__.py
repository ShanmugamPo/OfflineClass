"""API routers package.

Expected modules (added in later phases): auth, videos, clips, renders,
billing, admin, analytics. Each module exposes an `APIRouter` named
`router`, mounted in app.main under the `/api/v1` prefix.
"""

from app.routers import videos as videos

from .auth import router as auth_router
from .billing import router as billing_router
from .clips import router as clips_router
from .renders import router as renders_router

__all__ = [
    "auth_router",
    "billing_router",
    "clips_router",
    "renders_router",
    "videos",
]
