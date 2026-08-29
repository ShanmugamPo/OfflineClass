"""Clip endpoints: generate, list, inspect, adjust, and discard clips.

Mounted with an empty prefix (`prefix=""`) rather than e.g. `prefix="/clips"`
because this router intentionally serves two different path groups —
`/videos/{video_id}/clips...` (nested under a video) and `/clips/{id}...`
(clip-scoped) — each declared with its own explicit full path on `@router`.
A shared prefix would only fit one of the two groups.

Long-running work (highlight scoring via LLM, ffmpeg cutting, upload) is
never performed inline here — POST /videos/{video_id}/clips/generate only
enqueues a Celery task and returns immediately.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import NotFoundError, UnauthorizedError, ValidationError
from app.models import User
from app.models.clip import Clip, ClipStatus
from app.models.video_job import VideoJob
from app.schemas.clip import ClipGenerateResponse, ClipResponse, ClipUpdate
from app.workers.clip_tasks import generate_clips_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["clips"])


def _get_owned_video_job(db: Session, video_id: int, user: User) -> VideoJob:
    """Load a VideoJob and verify the current user owns it, or raise."""

    video_job = db.query(VideoJob).filter(VideoJob.id == video_id).first()
    if video_job is None:
        raise NotFoundError("VideoJob")
    if video_job.user_id != user.id:
        raise UnauthorizedError("You do not have access to this video")
    return video_job


def _get_owned_clip(db: Session, clip_id: int, user: User) -> Clip:
    """Load a Clip and verify the current user owns its parent VideoJob, or raise."""

    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    if clip is None:
        raise NotFoundError("Clip")
    if clip.video_job.user_id != user.id:
        raise UnauthorizedError("You do not have access to this clip")
    return clip


@router.post(
    "/videos/{video_id}/clips/generate",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ClipGenerateResponse,
)
async def generate_clips(
    video_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ClipGenerateResponse:
    """Enqueue highlight detection and clip generation for a video.

    Returns 202 immediately; clips are created and rendered asynchronously
    by `generate_clips_task`.
    """

    _get_owned_video_job(db, video_id, user)
    generate_clips_task.delay(video_id)
    logger.info("Enqueued generate_clips_task for VideoJob %s", video_id)
    return ClipGenerateResponse(video_job_id=video_id)


@router.get("/videos/{video_id}/clips", response_model=list[ClipResponse])
async def list_clips_for_video(
    video_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Clip]:
    """List all candidate clips generated for a video."""

    video_job = _get_owned_video_job(db, video_id, user)
    return (
        db.query(Clip)
        .filter(Clip.video_job_id == video_job.id)
        .order_by(Clip.start_time.asc())
        .all()
    )


@router.get("/clips/{id}", response_model=ClipResponse)
async def get_clip(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Clip:
    """Retrieve a single clip's detail."""

    return _get_owned_clip(db, id, user)


@router.put("/clips/{id}", response_model=ClipResponse)
async def update_clip(
    id: int,
    payload: ClipUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Clip:
    """Adjust a clip's start/end time and mark it pending for re-render."""

    clip = _get_owned_clip(db, id, user)

    if payload.start_time is not None:
        clip.start_time = payload.start_time
    if payload.end_time is not None:
        clip.end_time = payload.end_time

    if payload.start_time is not None or payload.end_time is not None:
        if clip.end_time <= clip.start_time:
            raise ValidationError("end_time must be greater than start_time")
        clip.status = ClipStatus.pending
        clip.rendered_file_path = None

    db.add(clip)
    db.commit()
    db.refresh(clip)
    return clip


@router.delete("/clips/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_clip(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Discard a candidate clip."""

    clip = _get_owned_clip(db, id, user)
    db.delete(clip)
    db.commit()
