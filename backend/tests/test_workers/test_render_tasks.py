"""Tests for app.workers.render_tasks.

ffmpeg rendering and S3 download/upload are always mocked; tasks are invoked
as plain functions. `Clip.rendered_file_path` here is the S3 object key the
raw cut was uploaded to (see app.workers.clip_tasks), not a local path.
"""

from unittest.mock import patch

from app.models import Clip, ClipStatus, RenderJob, RenderJobStatus, Transcript, User, VideoJob, VideoJobStatus
from app.workers.render_tasks import _clip_relative_caption_segments, render_clip_task


def _make_user(task_db) -> User:
    user = User(email="worker@example.com", hashed_password="x", full_name="Worker User")
    task_db.add(user)
    task_db.commit()
    task_db.refresh(user)
    return user


def _make_clip(task_db, user, source_key="clips/1/1.mp4", **overrides) -> Clip:
    job = VideoJob(
        user_id=user.id,
        youtube_url="https://youtube.com/watch?v=abc123",
        status=VideoJobStatus.downloaded,
    )
    task_db.add(job)
    task_db.commit()
    task_db.refresh(job)

    defaults = dict(
        video_job_id=job.id,
        start_time=10.0,
        end_time=40.0,
        title="A clip",
        status=ClipStatus.ready,
        rendered_file_path=source_key,
    )
    defaults.update(overrides)
    clip = Clip(**defaults)
    task_db.add(clip)
    task_db.commit()
    task_db.refresh(clip)
    return clip


def _make_render_job(task_db, clip, **overrides) -> RenderJob:
    defaults = dict(clip_id=clip.id, style_preset="default", status=RenderJobStatus.queued)
    defaults.update(overrides)
    job = RenderJob(**defaults)
    task_db.add(job)
    task_db.commit()
    task_db.refresh(job)
    return job


def test_clip_relative_caption_segments_rebases_to_clip_timeline(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user, start_time=10.0, end_time=40.0)
    task_db.add(
        Transcript(
            video_job_id=clip.video_job_id,
            language="en",
            segments=[
                {"start": 0.0, "end": 5.0, "text": "before clip, dropped"},
                {"start": 8.0, "end": 15.0, "text": "overlaps clip start"},
                {"start": 45.0, "end": 50.0, "text": "after clip, dropped"},
            ],
            full_text="",
        )
    )
    task_db.commit()
    task_db.refresh(clip)

    segments = _clip_relative_caption_segments(clip)

    assert len(segments) == 1
    assert segments[0]["start"] == 0.0  # clamped to clip start, rebased to 0
    assert segments[0]["end"] == 5.0  # 15.0 - 10.0
    assert segments[0]["text"] == "overlaps clip start"


def test_clip_relative_caption_segments_no_transcript_returns_empty(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user)
    assert _clip_relative_caption_segments(clip) == []


def test_render_clip_task_success(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user, source_key="clips/1/1.mp4")
    render_job = _make_render_job(task_db, clip)

    with (
        patch("app.workers.render_tasks.download_file", return_value="/tmp/source.mp4") as mock_download,
        patch("app.workers.render_tasks.render_service.render_short") as mock_render,
        patch("app.workers.render_tasks.upload_file", return_value="renders/1/1.mp4") as mock_upload,
    ):
        render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.done
    assert render_job.output_file_path == "renders/1/1.mp4"
    mock_download.assert_called_once()
    mock_render.assert_called_once()
    mock_upload.assert_called_once()


def test_render_clip_task_missing_render_job_is_noop(patch_render_tasks_session, task_db):
    render_clip_task(999999)


def test_render_clip_task_missing_clip_marks_failed(patch_render_tasks_session, task_db):
    # No Clip row exists for this clip_id.
    render_job = RenderJob(clip_id=999999, style_preset="default", status=RenderJobStatus.queued)
    task_db.add(render_job)
    task_db.commit()
    task_db.refresh(render_job)

    render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.failed


def test_render_clip_task_missing_source_key_marks_failed(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user, source_key=None)
    render_job = _make_render_job(task_db, clip)

    render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.failed


def test_render_clip_task_marks_failed_when_download_raises(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user)
    render_job = _make_render_job(task_db, clip)

    with patch("app.workers.render_tasks.download_file", side_effect=RuntimeError("s3 down")):
        render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.failed


def test_render_clip_task_marks_failed_when_render_raises(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user)
    render_job = _make_render_job(task_db, clip)

    with (
        patch("app.workers.render_tasks.download_file", return_value="/tmp/source.mp4"),
        patch(
            "app.workers.render_tasks.render_service.render_short",
            side_effect=RuntimeError("ffmpeg failed"),
        ),
    ):
        render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.failed


def test_render_clip_task_marks_failed_when_upload_raises(patch_render_tasks_session, task_db):
    user = _make_user(task_db)
    clip = _make_clip(task_db, user)
    render_job = _make_render_job(task_db, clip)

    with (
        patch("app.workers.render_tasks.download_file", return_value="/tmp/source.mp4"),
        patch("app.workers.render_tasks.render_service.render_short"),
        patch("app.workers.render_tasks.upload_file", side_effect=RuntimeError("s3 down")),
    ):
        render_clip_task(render_job.id)

    task_db.refresh(render_job)
    assert render_job.status == RenderJobStatus.failed
