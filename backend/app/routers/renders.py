"""Render job endpoints: kick off a styled short render and check on it.

All actual ffmpeg work happens in the Celery task `render_clip_task` — these
handlers only ever create/read rows and enqueue work.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import NotFoundError, UnauthorizedError
from app.models import Clip, RenderJob, RenderJobStatus, User
from app.schemas.render import RenderJobCreate, RenderJobResponse
from app.services.storage_service import generate_presigned_url
from app.workers.render_tasks import render_clip_task

logger = logging.getLogger(__name__)

router = APIRouter(tags=["renders"])


def _get_owned_clip(db: Session, clip_id: int, user: User) -> Clip:
    """Load a Clip and verify the current user owns its parent VideoJob, or raise."""

    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if clip is None:
        raise NotFoundError("Clip")
    if clip.video_job.user_id != user.id:
        raise UnauthorizedError("You do not have access to this clip")
    return clip


def _get_owned_render_job(db: Session, render_id: int, user: User) -> RenderJob:
    """Load a RenderJob and verify the current user owns its clip's parent VideoJob, or raise."""

    job = db.query(RenderJob).filter(RenderJob.id == render_id).first()
    if job is None:
        raise NotFoundError("RenderJob")
    if job.clip.video_job.user_id != user.id:
        raise UnauthorizedError("You do not have access to this render job")
    return job


@router.post(
    "/clips/{clip_id}/render",
    response_model=RenderJobResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_render_job(
    clip_id: int,
    payload: RenderJobCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RenderJob:
    """Queue a new render (reframe + captions + B-roll) for a Clip."""

    clip = _get_owned_clip(db, clip_id, user)

    job = RenderJob(
        clip_id=clip.id,
        style_preset=payload.style_preset,
        status=RenderJobStatus.queued,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    render_clip_task.delay(job.id)
    logger.info("Enqueued render_clip_task for RenderJob %s (clip=%s)", job.id, clip_id)

    return job


@router.get("/renders/{render_id}", response_model=RenderJobResponse)
async def get_render_job(
    render_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RenderJob:
    """Return the current status/result of a render job."""

    return _get_owned_render_job(db, render_id, user)


@router.get("/renders/{render_id}/download")
async def download_render(
    render_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RedirectResponse:
    """Redirect (307) to a presigned S3 URL for the finished render.

    Design choice: a 307 redirect (rather than returning the URL as JSON) so
    this endpoint can be used directly as a video `src`/download link from
    the frontend without an extra client-side round trip to unwrap a JSON
    body. The redirect is temporary (307) since presigned URLs expire and
    must be regenerated on every request.
    """

    job = _get_owned_render_job(db, render_id, user)
    if job.status != RenderJobStatus.done or not job.output_file_path:
        raise NotFoundError("Rendered output")

    url = generate_presigned_url(job.output_file_path)
    return RedirectResponse(url=url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
