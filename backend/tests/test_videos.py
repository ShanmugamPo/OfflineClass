"""Tests for /api/v1/videos.

`youtube_service` and the Celery `.delay()` dispatch are always mocked here
- this suite never invokes yt-dlp or a real worker.
"""

from unittest.mock import patch

from app.models import VideoJob, VideoJobStatus

VIDEOS = "/api/v1/videos"


def _make_video_job(db_session, user, status=VideoJobStatus.downloaded) -> VideoJob:
    job = VideoJob(user_id=user.id, youtube_url="https://youtube.com/watch?v=abc123", status=status)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


def test_create_video_job_enqueues_task(client, auth_headers):
    with (
        patch("app.routers.videos.youtube_service.validate_youtube_url") as mock_validate,
        patch("app.routers.videos.process_video_job.delay") as mock_delay,
    ):
        response = client.post(
            f"{VIDEOS}/",
            headers=auth_headers,
            json={"youtube_url": "https://www.youtube.com/watch?v=abc123"},
        )

    assert response.status_code == 201
    body = response.json()
    assert body["youtube_url"] == "https://www.youtube.com/watch?v=abc123"
    assert body["status"] == "queued"

    mock_validate.assert_called_once_with("https://www.youtube.com/watch?v=abc123")
    mock_delay.assert_called_once_with(body["id"])


def test_create_video_job_rejects_invalid_url(client, auth_headers):
    from app.exceptions import ValidationError

    with patch(
        "app.routers.videos.youtube_service.validate_youtube_url",
        side_effect=ValidationError("Not a valid YouTube URL"),
    ):
        response = client.post(
            f"{VIDEOS}/",
            headers=auth_headers,
            json={"youtube_url": "https://example.com/not-youtube"},
        )

    assert response.status_code == 422


def test_create_video_job_requires_authentication(client):
    response = client.post(f"{VIDEOS}/", json={"youtube_url": "https://youtube.com/watch?v=abc123"})
    assert response.status_code == 401


def test_list_video_jobs_scoped_to_current_user(client, auth_headers, test_user, other_user, db_session):
    _make_video_job(db_session, test_user)
    _make_video_job(db_session, other_user)

    response = client.get(f"{VIDEOS}/", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["youtube_url"] == "https://youtube.com/watch?v=abc123"


def test_get_video_job_detail(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)

    response = client.get(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == job.id


def test_get_video_job_returns_404_for_other_users_job(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)

    response = client.get(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 404


def test_get_video_job_returns_404_for_missing_job(client, auth_headers):
    response = client.get(f"{VIDEOS}/999999", headers=auth_headers)
    assert response.status_code == 404


def test_delete_video_job_conflicts_while_queued(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user, status=VideoJobStatus.queued)

    response = client.delete(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 409


def test_delete_video_job_conflicts_while_downloading(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user, status=VideoJobStatus.downloading)

    response = client.delete(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 409


def test_delete_video_job_succeeds_when_downloaded(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user, status=VideoJobStatus.downloaded)

    response = client.delete(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 204

    assert db_session.query(VideoJob).filter(VideoJob.id == job.id).first() is None


def test_delete_video_job_404_for_other_users_job(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user, status=VideoJobStatus.downloaded)

    response = client.delete(f"{VIDEOS}/{job.id}", headers=auth_headers)
    assert response.status_code == 404


def test_get_video_transcript_404_when_not_ready(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)

    response = client.get(f"{VIDEOS}/{job.id}/transcript", headers=auth_headers)
    assert response.status_code == 404


def test_get_video_transcript_srt_404_when_not_ready(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)

    response = client.get(f"{VIDEOS}/{job.id}/transcript/srt", headers=auth_headers)
    assert response.status_code == 404
