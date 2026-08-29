"""Tests for app.workers.video_tasks.

yt-dlp, S3, and faster-whisper are always mocked; tasks are invoked as plain
functions (Celery tasks are callable directly without a broker).
"""

from unittest.mock import patch

from app.exceptions import ValidationError
from app.models import Transcript, User, VideoJob, VideoJobStatus
from app.services.transcription_service import TranscriptionResult
from app.services.youtube_service import VideoMetadata
from app.workers.video_tasks import process_video_job, transcribe_video_job

pytestmark = None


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
        status=VideoJobStatus.queued,
    )
    defaults.update(overrides)
    job = VideoJob(**defaults)
    task_db.add(job)
    task_db.commit()
    task_db.refresh(job)
    return job


def test_process_video_job_success_marks_downloaded_and_enqueues_transcription(
    patch_video_tasks_session, task_db
):
    user = _make_user(task_db)
    job = _make_job(task_db, user)

    with (
        patch(
            "app.workers.video_tasks.youtube_service.get_video_metadata",
            return_value=VideoMetadata(title="A Video", duration=120),
        ),
        patch(
            "app.workers.video_tasks.youtube_service.download_video",
            return_value="/tmp/whatever/source.mp4",
        ),
        patch("app.workers.video_tasks.storage_service.upload_file", return_value="videos/1/1/source.mp4"),
        patch("app.workers.video_tasks.transcribe_video_job.delay") as mock_delay,
    ):
        process_video_job(job.id)

    task_db.refresh(job)
    assert job.status == VideoJobStatus.downloaded
    assert job.title == "A Video"
    assert job.duration_seconds == 120
    assert job.source_file_path == "videos/1/1/source.mp4"
    mock_delay.assert_called_once_with(job.id)


def test_process_video_job_missing_job_is_noop(patch_video_tasks_session, task_db):
    # Should not raise even though no VideoJob exists.
    process_video_job(999999)


def test_process_video_job_marks_failed_on_app_exception(patch_video_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)

    with (
        patch(
            "app.workers.video_tasks.youtube_service.get_video_metadata",
            side_effect=ValidationError("This video is private"),
        ),
        patch("app.workers.video_tasks.transcribe_video_job.delay") as mock_delay,
    ):
        process_video_job(job.id)

    task_db.refresh(job)
    assert job.status == VideoJobStatus.failed
    mock_delay.assert_not_called()


def test_process_video_job_marks_failed_on_unexpected_exception(patch_video_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user)

    with patch(
        "app.workers.video_tasks.youtube_service.get_video_metadata",
        side_effect=RuntimeError("boom"),
    ):
        process_video_job(job.id)

    task_db.refresh(job)
    assert job.status == VideoJobStatus.failed


def test_transcribe_video_job_success_creates_transcript(patch_video_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(
        task_db, user, status=VideoJobStatus.downloaded, source_file_path="videos/1/1/source.mp4"
    )

    result = TranscriptionResult(
        language="en", full_text="hello world", segments=[{"start": 0.0, "end": 1.0, "text": "hello world"}]
    )
    with (
        patch("app.workers.video_tasks.storage_service.download_file", return_value="/tmp/local.mp4"),
        patch("app.workers.video_tasks.transcription_service.transcribe_audio", return_value=result),
    ):
        transcribe_video_job(job.id)

    transcript = task_db.query(Transcript).filter(Transcript.video_job_id == job.id).first()
    assert transcript is not None
    assert transcript.language == "en"
    assert transcript.full_text == "hello world"

    task_db.refresh(job)
    # Status is left as `downloaded`; transcript readiness signals completion.
    assert job.status == VideoJobStatus.downloaded


def test_transcribe_video_job_updates_existing_transcript(patch_video_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(
        task_db, user, status=VideoJobStatus.downloaded, source_file_path="videos/1/1/source.mp4"
    )
    task_db.add(Transcript(video_job_id=job.id, language="fr", segments=[], full_text="old"))
    task_db.commit()

    result = TranscriptionResult(language="en", full_text="new text", segments=[])
    with (
        patch("app.workers.video_tasks.storage_service.download_file", return_value="/tmp/local.mp4"),
        patch("app.workers.video_tasks.transcription_service.transcribe_audio", return_value=result),
    ):
        transcribe_video_job(job.id)

    transcripts = task_db.query(Transcript).filter(Transcript.video_job_id == job.id).all()
    assert len(transcripts) == 1
    assert transcripts[0].language == "en"
    assert transcripts[0].full_text == "new text"


def test_transcribe_video_job_missing_job_is_noop(patch_video_tasks_session, task_db):
    transcribe_video_job(999999)


def test_transcribe_video_job_fails_without_source_file(patch_video_tasks_session, task_db):
    user = _make_user(task_db)
    job = _make_job(task_db, user, status=VideoJobStatus.downloaded, source_file_path=None)

    transcribe_video_job(job.id)

    task_db.refresh(job)
    assert job.status == VideoJobStatus.failed


def test_transcribe_video_job_marks_failed_on_transcription_error(patch_video_tasks_session, task_db):
    from app.services.transcription_service import TranscriptionError

    user = _make_user(task_db)
    job = _make_job(
        task_db, user, status=VideoJobStatus.downloaded, source_file_path="videos/1/1/source.mp4"
    )

    with (
        patch("app.workers.video_tasks.storage_service.download_file", return_value="/tmp/local.mp4"),
        patch(
            "app.workers.video_tasks.transcription_service.transcribe_audio",
            side_effect=TranscriptionError("failed to transcribe"),
        ),
    ):
        transcribe_video_job(job.id)

    task_db.refresh(job)
    assert job.status == VideoJobStatus.failed
