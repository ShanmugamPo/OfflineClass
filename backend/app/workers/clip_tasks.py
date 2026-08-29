"""Celery tasks for turning a transcribed VideoJob into candidate clips.

Pipeline: load the VideoJob's Transcript -> ask highlight_service for
candidate highlight windows -> create `Clip` rows (status=pending) -> cut
each one out of the source video with ffmpeg -> upload the raw cut to
object storage -> mark the clip ready (or failed).

Never call the LLM or ffmpeg inline in a request handler — this task is the
only place that should do so for the clip-generation flow.
"""

from __future__ import annotations

import logging
import os
import tempfile

from app.database import SessionLocal
from app.models.clip import Clip, ClipStatus
from app.models.video_job import VideoJob
from app.services.clip_cutting_service import ClipCuttingError, cut_clip
from app.services.highlight_service import score_transcript_segments

# NOTE: storage_service belongs to the ingestion module owned by another
# agent. It may not exist yet at the time this file is written; the import
# assumes the eventual signature `upload_file(local_path: str, key: str) -> str`.
from app.services.storage_service import upload_file
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="clips.generate_clips_task", bind=True, max_retries=0)
def generate_clips_task(self, video_job_id: int) -> None:
    """Generate candidate clips for a VideoJob from its ready Transcript.

    Loads the VideoJob and its Transcript, scores highlight candidates,
    persists a `Clip` row per candidate, cuts each clip with ffmpeg, uploads
    the result to object storage, and updates each clip's status to
    `ready` or `failed` independently (one clip failing does not abort the
    others).
    """

    db = SessionLocal()
    try:
        video_job = db.query(VideoJob).filter(VideoJob.id == video_job_id).first()
        if video_job is None:
            logger.warning("generate_clips_task: VideoJob %s not found", video_job_id)
            return

        transcript = video_job.transcript
        if transcript is None:
            logger.warning(
                "generate_clips_task: VideoJob %s has no transcript yet", video_job_id
            )
            return

        if not video_job.source_file_path:
            logger.warning(
                "generate_clips_task: VideoJob %s has no source_file_path", video_job_id
            )
            return

        candidates = score_transcript_segments(transcript)
        if not candidates:
            logger.warning(
                "generate_clips_task: no highlight candidates found for VideoJob %s",
                video_job_id,
            )
            return

        clips: list[Clip] = []
        for candidate in candidates:
            clip = Clip(
                video_job_id=video_job.id,
                start_time=candidate["start_time"],
                end_time=candidate["end_time"],
                title=candidate["title"],
                score=candidate["score"],
                status=ClipStatus.pending,
            )
            db.add(clip)
            clips.append(clip)
        db.commit()
        for clip in clips:
            db.refresh(clip)

        for clip in clips:
            _render_and_upload_clip(db, clip, video_job.source_file_path)
    finally:
        db.close()


def _render_and_upload_clip(db, clip: Clip, source_file_path: str) -> None:
    """Cut, upload, and finalize the status of a single clip.

    Any failure is caught and recorded on the clip as `failed` rather than
    propagated, so one bad clip doesn't abort the rest of the batch.
    """

    clip.status = ClipStatus.rendering
    db.add(clip)
    db.commit()

    tmp_dir = tempfile.mkdtemp(prefix=f"clip-{clip.id}-")
    local_path = os.path.join(tmp_dir, f"clip-{clip.id}.mp4")

    try:
        cut_clip(source_file_path, clip.start_time, clip.end_time, local_path)

        storage_key = f"clips/{clip.video_job_id}/{clip.id}.mp4"
        remote_path = upload_file(local_path, storage_key)

        clip.rendered_file_path = remote_path
        clip.status = ClipStatus.ready
        db.add(clip)
        db.commit()
    except ClipCuttingError:
        logger.warning("Failed to cut clip %s", clip.id, exc_info=True)
        clip.status = ClipStatus.failed
        db.add(clip)
        db.commit()
    except Exception:
        logger.warning("Failed to render/upload clip %s", clip.id, exc_info=True)
        clip.status = ClipStatus.failed
        db.add(clip)
        db.commit()
    finally:
        try:
            if os.path.exists(local_path):
                os.remove(local_path)
            os.rmdir(tmp_dir)
        except OSError:
            logger.debug("Could not clean up temp dir %s", tmp_dir, exc_info=True)
