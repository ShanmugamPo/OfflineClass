"""Celery task(s) for the render (captions + reframe + B-roll) pipeline.

Rendering is CPU/ffmpeg-bound and must never run inline in a FastAPI request
handler — `routers/renders.py` only enqueues `render_clip_task`.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any

from app.database import SessionLocal
from app.models import Clip, RenderJob, RenderJobStatus
from app.services import render_service
from app.services.storage_service import download_file, upload_file
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _clip_relative_caption_segments(clip: Clip) -> list[dict[str, Any]]:
    """Return transcript segments overlapping the clip's [start, end) range.

    Timestamps are re-based to the clip's own timeline (0.0 == clip start)
    so `render_service.render_short` can burn them in directly against the
    trimmed clip file.
    """

    transcript = clip.video_job.transcript if clip.video_job is not None else None
    if transcript is None:
        return []

    relative_segments: list[dict[str, Any]] = []
    for seg in transcript.segments or []:
        seg_start = float(seg.get("start", 0.0))
        seg_end = float(seg.get("end", 0.0))
        if seg_end <= clip.start_time or seg_start >= clip.end_time:
            continue  # no overlap with this clip's time range

        rel_start = max(seg_start, clip.start_time) - clip.start_time
        rel_end = min(seg_end, clip.end_time) - clip.start_time
        relative_segments.append(
            {"start": rel_start, "end": rel_end, "text": seg.get("text", "")}
        )
    return relative_segments


@celery_app.task(name="app.workers.render_tasks.render_clip_task", bind=True)
def render_clip_task(self, render_job_id: int) -> None:
    """Render the final styled short for a RenderJob and upload it to storage."""

    db = SessionLocal()
    try:
        job = db.query(RenderJob).filter(RenderJob.id == render_job_id).first()
        if job is None:
            logger.error("render_clip_task: RenderJob %s not found", render_job_id)
            return

        job.status = RenderJobStatus.rendering
        db.commit()

        clip = db.query(Clip).filter(Clip.id == job.clip_id).first()
        if clip is None:
            logger.error(
                "render_clip_task: Clip %s not found for RenderJob %s", job.clip_id, render_job_id
            )
            job.status = RenderJobStatus.failed
            db.commit()
            return

        # Clip.rendered_file_path holds the S3 object key that
        # clip_tasks.generate_clips_task uploaded the raw cut clip to (not a
        # local path) — download it to a local temp file before rendering.
        source_key = clip.rendered_file_path
        if not source_key:
            logger.error(
                "render_clip_task: no source clip storage key for Clip %s", clip.id
            )
            job.status = RenderJobStatus.failed
            db.commit()
            return

        captions_segments = _clip_relative_caption_segments(clip)

        with tempfile.TemporaryDirectory(prefix="tharunam_render_") as tmp_dir:
            source_clip_path = str(Path(tmp_dir) / f"source_{clip.id}.mp4")
            try:
                download_file(source_key, source_clip_path)
            except Exception:
                logger.exception(
                    "render_clip_task: failed to download source clip for RenderJob %s", render_job_id
                )
                job.status = RenderJobStatus.failed
                db.commit()
                return

            dest_path = str(Path(tmp_dir) / f"render_{render_job_id}.mp4")

            try:
                render_service.render_short(
                    source_clip_path=source_clip_path,
                    dest_path=dest_path,
                    style_preset=job.style_preset,
                    captions_segments=captions_segments,
                )
            except Exception:
                logger.exception("render_clip_task: render failed for RenderJob %s", render_job_id)
                job.status = RenderJobStatus.failed
                db.commit()
                return

            storage_key = f"renders/{clip.id}/{render_job_id}.mp4"
            try:
                upload_file(dest_path, storage_key)
            except Exception:
                logger.exception("render_clip_task: upload failed for RenderJob %s", render_job_id)
                job.status = RenderJobStatus.failed
                db.commit()
                return

        job.output_file_path = storage_key
        job.status = RenderJobStatus.done
        db.commit()
        logger.info("render_clip_task: RenderJob %s done -> %s", render_job_id, storage_key)
    finally:
        db.close()
