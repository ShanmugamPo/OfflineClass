"""Tests for app.workers.clip_tasks.

The LLM highlight scorer and ffmpeg cutting are always mocked; tasks are
invoked as plain functions.
"""

from unittest.mock import patch

from app.models import Clip, ClipStatus, Transcript, User, VideoJob, VideoJobStatus
from app.services.clip_cutting_service import ClipCuttingError
from app.workers.clip_tasks import generate_clips_task


def _make_user(task_db) -> User:
    user = User(email="worker@example.com", hashed_password="x", full_name="Worker User")
    task_db.add(user)
    task_db.commit()
    task_db.refresh(user)
    return user


def _make_job(task_db, user, **overrides) -> VideoJob:
    defaults = dict(
        user_id=user.id,
        youtube_url="https://youtube.com/watch?v=abc123",
        status=VideoJobStatus.downloaded,
        source_file_path="videos/1/1/source.mp4",
    )
    defaults.update(overrides)
    job = VideoJob(**defaults)
    task_db.add(job)
    task_db.commit()
    task_db.refresh(job)
    return job


def _attach_transcript(task_db, job) -> Transcript:
    transcript = Transcript(
        video_job_id=job.id,
        language="en",
        segments=[{"start": 0.0, "end": 30.0, "text": "hello world"}],
        full_text="hello world",
    )
    task_db.add(transcript)
    task_db.commit()
    return transcript


def test_generate_clips_task_creates_and_renders_clips(patch_clip_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)
    _attach_transcript(task_db, job)

    candidates = [
        {"start_time": 0.0, "end_time": 20.0, "title": "Highlight 1", "score": 0.9},
        {"start_time": 20.0, "end_time": 30.0, "title": "Highlight 2", "score": 0.7},
    ]

    with (
        patch("app.workers.clip_tasks.score_transcript_segments", return_value=candidates),
        patch("app.workers.clip_tasks.cut_clip", return_value="/tmp/clip.mp4"),
        patch("app.workers.clip_tasks.upload_file", return_value="clips/1/1.mp4"),
    ):
        generate_clips_task(job.id)

    clips = task_db.query(Clip).filter(Clip.video_job_id == job.id).order_by(Clip.start_time).all()
    assert len(clips) == 2
    assert all(c.status == ClipStatus.ready for c in clips)
    assert clips[0].rendered_file_path == "clips/1/1.mp4"


def test_generate_clips_task_marks_clip_failed_on_cutting_error(patch_clip_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)
    _attach_transcript(task_db, job)

    candidates = [{"start_time": 0.0, "end_time": 20.0, "title": "Highlight 1", "score": 0.9}]

    with (
        patch("app.workers.clip_tasks.score_transcript_segments", return_value=candidates),
        patch("app.workers.clip_tasks.cut_clip", side_effect=ClipCuttingError("ffmpeg exploded")),
    ):
        generate_clips_task(job.id)

    clip = task_db.query(Clip).filter(Clip.video_job_id == job.id).first()
    assert clip.status == ClipStatus.failed


def test_generate_clips_task_marks_clip_failed_on_unexpected_upload_error(
    patch_clip_tasks_session, task_db
):
    user = _make_user(task_db)
    job = _make_job(task_db, user)
    _attach_transcript(task_db, job)

    candidates = [{"start_time": 0.0, "end_time": 20.0, "title": "Highlight 1", "score": 0.9}]

    with (
        patch("app.workers.clip_tasks.score_transcript_segments", return_value=candidates),
        patch("app.workers.clip_tasks.cut_clip", return_value="/tmp/clip.mp4"),
        patch("app.workers.clip_tasks.upload_file", side_effect=RuntimeError("s3 down")),
    ):
        generate_clips_task(job.id)

    clip = task_db.query(Clip).filter(Clip.video_job_id == job.id).first()
    assert clip.status == ClipStatus.failed


def test_generate_clips_task_missing_video_job_is_noop(patch_clip_tasks_session, task_db):
    generate_clips_task(999999)


def test_generate_clips_task_no_transcript_is_noop(patch_clip_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)

    generate_clips_task(job.id)

    assert task_db.query(Clip).filter(Clip.video_job_id == job.id).count() == 0


def test_generate_clips_task_no_source_file_is_noop(patch_clip_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user, source_file_path=None)
    _attach_transcript(task_db, job)

    generate_clips_task(job.id)

    assert task_db.query(Clip).filter(Clip.video_job_id == job.id).count() == 0


def test_generate_clips_task_no_candidates_is_noop(patch_clip_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)
    _attach_transcript(task_db, job)

    with patch("app.workers.clip_tasks.score_transcript_segments", return_value=[]):
        generate_clips_task(job.id)

    assert task_db.query(Clip).filter(Clip.video_job_id == job.id).count() == 0
