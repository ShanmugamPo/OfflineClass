"""Celery tasks for the video ingestion + transcription pipeline.

Each task opens its own DB session (Celery workers are long-lived processes;
sessions must not be shared across task invocations or threads).
"""

from __future__ import annotations

import logging
import os
import tempfile

from app.database import SessionLocal
from app.exceptions import AppException
from app.models import Transcript, VideoJob, VideoJobStatus
from app.services import storage_service, transcription_service, youtube_service
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.video_tasks.process_video_job", bind=True, max_retries=2)
def process_video_job(self, video_job_id: int) -> None:
    """Download a queued VideoJob's source video and upload it to S3.

    On success, transitions the job to `downloaded` and enqueues
    `transcribe_video_job`. On failure, transitions the job to `failed`.
    """

    db = SessionLocal()
    local_path: str | None = None
    try:
        job = db.query(VideoJob).filter(VideoJob.id == video_job_id).first()
        if job is None:
            logger.error("process_video_job: VideoJob %s not found", video_job_id)
            return

        job.status = VideoJobStatus.downloading
        db.add(job)
        db.commit()

        try:
            metadata = youtube_service.get_video_metadata(job.youtube_url)
            job.title = metadata.title
            job.duration_seconds = metadata.duration
            db.add(job)
            db.commit()

            tmp_dir = tempfile.mkdtemp(prefix=f"video_job_{video_job_id}_")
            local_path = os.path.join(tmp_dir, "source")
            downloaded_path = youtube_service.download_video(job.youtube_url, local_path)

            ext = os.path.splitext(downloaded_path)[1]
            s3_key = f"videos/{job.user_id}/{video_job_id}/source{ext}"
            storage_service.upload_file(downloaded_path, s3_key)

            job.source_file_path = s3_key
            job.status = VideoJobStatus.downloaded
            db.add(job)
            db.commit()

            logger.info("VideoJob %s downloaded and uploaded to %s", video_job_id, s3_key)

        except AppException as exc:
            logger.warning("VideoJob %s failed during processing: %s", video_job_id, exc.message)
            job.status = VideoJobStatus.failed
            db.add(job)
            db.commit()
            return
        except Exception:
            logger.exception("VideoJob %s failed with an unexpected error", video_job_id)
            job.status = VideoJobStatus.failed
            db.add(job)
            db.commit()
            return

        transcribe_video_job.delay(video_job_id)
    finally:
        db.close()
        if local_path is not None:
            _cleanup_dir(os.path.dirname(local_path))


@celery_app.task(name="app.workers.video_tasks.transcribe_video_job", bind=True, max_retries=2)
def transcribe_video_job(self, video_job_id: int) -> None:
    """Transcribe a downloaded VideoJob's source video and persist the Transcript.

    Does not change VideoJob.status on success (the job remains `downloaded`;
    transcript readiness is signaled by the existence of a Transcript row).
    On failure, transitions the job to `failed`.
    """

    db = SessionLocal()
    local_dir: str | None = None
    try:
        job = db.query(VideoJob).filter(VideoJob.id == video_job_id).first()
        if job is None:
            logger.error("transcribe_video_job: VideoJob %s not found", video_job_id)
            return

        if not job.source_file_path:
            logger.error("transcribe_video_job: VideoJob %s has no source_file_path", video_job_id)
            job.status = VideoJobStatus.failed
            db.add(job)
            db.commit()
            return

        try:
            local_dir = tempfile.mkdtemp(prefix=f"transcribe_{video_job_id}_")
            ext = os.path.splitext(job.source_file_path)[1] or ".mp4"
            local_path = os.path.join(local_dir, f"source{ext}")
            storage_service.download_file(job.source_file_path, local_path)

            result = transcription_service.transcribe_audio(local_path)

            existing = (
                db.query(Transcript).filter(Transcript.video_job_id == video_job_id).first()
            )
            if existing is not None:
                existing.language = result.language
                existing.segments = result.segments
                existing.full_text = result.full_text
                db.add(existing)
            else:
                db.add(
                    Transcript(
                        video_job_id=video_job_id,
                        language=result.language,
                        segments=result.segments,
                        full_text=result.full_text,
                    )
                )
            db.commit()

            logger.info("VideoJob %s transcription complete", video_job_id)

        except AppException as exc:
            logger.warning(
                "VideoJob %s failed during transcription: %s", video_job_id, exc.message
            )
            job.status = VideoJobStatus.failed
            db.add(job)
            db.commit()
        except Exception:
            logger.exception("VideoJob %s failed transcription unexpectedly", video_job_id)
            job.status = VideoJobStatus.failed
            db.add(job)
            db.commit()
    finally:
        db.close()
        if local_dir is not None:
            _cleanup_dir(local_dir)


def _cleanup_dir(path: str) -> None:
    """Best-effort removal of a temporary download/transcription directory."""

    import shutil

    try:
        shutil.rmtree(path, ignore_errors=True)
    except OSError:
        logger.warning("Failed to clean up temp directory %s", path, exc_info=True)
