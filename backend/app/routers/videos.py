"""Video ingestion + transcription endpoints.

Long-running work (download, transcription) is always dispatched to Celery
via `.delay()` — never executed inline in a request handler.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Transcript, User, VideoJob, VideoJobStatus
from app.schemas.video import TranscriptResponse, VideoJobCreate, VideoJobResponse
from app.services import youtube_service
from app.workers.video_tasks import process_video_job

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/videos", tags=["videos"])


def _get_owned_job(db: Session, job_id: int, user: User) -> VideoJob:
    job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
    if job is None or job.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video job not found")
    return job


def _segments_to_srt(segments: list[dict]) -> str:
    """Render transcript segments as SRT-formatted subtitle text."""

    def _format_timestamp(seconds: float) -> str:
        millis_total = round(seconds * 1000)
        hours, remainder = divmod(millis_total, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        secs, millis = divmod(remainder, 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    lines: list[str] = []
    for index, segment in enumerate(segments, start=1):
        start = _format_timestamp(float(segment.get("start", 0.0)))
        end = _format_timestamp(float(segment.get("end", 0.0)))
        text = str(segment.get("text", "")).strip()
        lines.append(str(index))
        lines.append(f"{start} --> {end}")
        lines.append(text)
        lines.append("")

    return "\n".join(lines)


@router.post("/", response_model=VideoJobResponse, status_code=status.HTTP_201_CREATED)
async def create_video_job(
    payload: VideoJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJob:
    """Submit a YouTube URL for ingestion. Validates the URL, creates a queued
    VideoJob, and enqueues background processing."""

    # validate_youtube_url makes a real network call (yt-dlp metadata probe),
    # so it must not block the event loop — run it in FastAPI's threadpool.
    await run_in_threadpool(youtube_service.validate_youtube_url, payload.youtube_url)

    job = VideoJob(
        user_id=current_user.id,
        youtube_url=payload.youtube_url,
        status=VideoJobStatus.queued,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    process_video_job.delay(job.id)
    logger.info("Enqueued process_video_job for VideoJob %s (user=%s)", job.id, current_user.id)

    return job


@router.get("/", response_model=list[VideoJobResponse])
async def list_video_jobs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[VideoJob]:
    """List the current user's video jobs, most recent first."""

    return (
        db.query(VideoJob)
        .filter(VideoJob.user_id == current_user.id)
        .order_by(VideoJob.created_at.desc())
        .all()
    )


@router.get("/{job_id}", response_model=VideoJobResponse)
async def get_video_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VideoJob:
    """Get a single video job owned by the current user."""

    return _get_owned_job(db, job_id, current_user)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_video_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    """Delete/cancel a video job. Rejects deletion of an actively-processing job."""

    job = _get_owned_job(db, job_id, current_user)

    if job.status in (VideoJobStatus.queued, VideoJobStatus.downloading):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a video job that is actively processing",
        )

    db.delete(job)
    db.commit()


@router.get("/{job_id}/transcript", response_model=TranscriptResponse)
async def get_video_transcript(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Transcript:
    """Get the transcript for a video job. 404 if not yet available."""

    job = _get_owned_job(db, job_id, current_user)

    transcript = db.query(Transcript).filter(Transcript.video_job_id == job.id).first()
    if transcript is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript is not ready yet",
        )
    return transcript


@router.get("/{job_id}/transcript/srt", response_class=PlainTextResponse)
async def get_video_transcript_srt(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> str:
    """Get the transcript for a video job formatted as SRT subtitles."""

    job = _get_owned_job(db, job_id, current_user)

    transcript = db.query(Transcript).filter(Transcript.video_job_id == job.id).first()
    if transcript is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript is not ready yet",
        )

    return _segments_to_srt(transcript.segments)
