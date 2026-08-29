"""Tests for the clip endpoints (nested under /videos/{id}/clips and /clips/{id}).

`generate_clips_task.delay` is always mocked - this suite never runs real
highlight scoring or ffmpeg cutting.
"""

from unittest.mock import patch

from app.models import Clip, ClipStatus, VideoJob, VideoJobStatus

API = "/api/v1"


def _make_video_job(db_session, user) -> VideoJob:
    job = VideoJob(
        user_id=user.id,
        youtube_url="https://youtube.com/watch?v=abc123",
        status=VideoJobStatus.downloaded,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


def _make_clip(db_session, video_job, **overrides) -> Clip:
    defaults = dict(
        video_job_id=video_job.id,
        start_time=0.0,
        end_time=30.0,
        title="A candidate clip",
        score=0.8,
        status=ClipStatus.pending,
    )
    defaults.update(overrides)
    clip = Clip(**defaults)
    db_session.add(clip)
    db_session.commit()
    db_session.refresh(clip)
    return clip


def test_generate_clips_enqueues_task(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)

    with patch("app.routers.clips.generate_clips_task.delay") as mock_delay:
        response = client.post(f"{API}/videos/{job.id}/clips/generate", headers=auth_headers)

    assert response.status_code == 202
    assert response.json()["video_job_id"] == job.id
    mock_delay.assert_called_once_with(job.id)


def test_generate_clips_requires_ownership(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)

    with patch("app.routers.clips.generate_clips_task.delay") as mock_delay:
        response = client.post(f"{API}/videos/{job.id}/clips/generate", headers=auth_headers)

    assert response.status_code == 401
    mock_delay.assert_not_called()


def test_generate_clips_404_for_missing_video(client, auth_headers):
    response = client.post(f"{API}/videos/999999/clips/generate", headers=auth_headers)
    assert response.status_code == 404


def test_list_clips_for_video(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)
    _make_clip(db_session, job, start_time=10.0, end_time=20.0)
    _make_clip(db_session, job, start_time=0.0, end_time=5.0)

    response = client.get(f"{API}/videos/{job.id}/clips", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 2
    # Ordered by start_time ascending.
    assert body[0]["start_time"] == 0.0


def test_list_clips_requires_ownership(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)
    _make_clip(db_session, job)

    response = client.get(f"{API}/videos/{job.id}/clips", headers=auth_headers)
    assert response.status_code == 401


def test_get_clip_detail(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)
    clip = _make_clip(db_session, job)

    response = client.get(f"{API}/clips/{clip.id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == clip.id


def test_get_clip_requires_ownership(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)
    clip = _make_clip(db_session, job)

    response = client.get(f"{API}/clips/{clip.id}", headers=auth_headers)
    assert response.status_code == 401


def test_get_clip_404_for_missing_clip(client, auth_headers):
    response = client.get(f"{API}/clips/999999", headers=auth_headers)
    assert response.status_code == 404


def test_update_clip_adjusts_trim_and_resets_to_pending(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)
    clip = _make_clip(db_session, job, status=ClipStatus.ready, rendered_file_path="clips/1/1.mp4")

    response = client.put(
        f"{API}/clips/{clip.id}",
        headers=auth_headers,
        json={"start_time": 5.0, "end_time": 25.0},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["start_time"] == 5.0
    assert body["end_time"] == 25.0
    assert body["status"] == "pending"
    assert body["rendered_file_path"] is None


def test_update_clip_rejects_invalid_range(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)
    clip = _make_clip(db_session, job)

    response = client.put(
        f"{API}/clips/{clip.id}",
        headers=auth_headers,
        json={"start_time": 20.0, "end_time": 10.0},
    )
    assert response.status_code == 422


def test_update_clip_requires_ownership(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)
    clip = _make_clip(db_session, job)

    response = client.put(
        f"{API}/clips/{clip.id}",
        headers=auth_headers,
        json={"start_time": 1.0, "end_time": 2.0},
    )
    assert response.status_code == 401


def test_delete_clip(client, auth_headers, test_user, db_session):
    job = _make_video_job(db_session, test_user)
    clip = _make_clip(db_session, job)

    response = client.delete(f"{API}/clips/{clip.id}", headers=auth_headers)
    assert response.status_code == 204
    assert db_session.query(Clip).filter(Clip.id == clip.id).first() is None


def test_delete_clip_requires_ownership(client, auth_headers, other_user, db_session):
    job = _make_video_job(db_session, other_user)
    clip = _make_clip(db_session, job)

    response = client.delete(f"{API}/clips/{clip.id}", headers=auth_headers)
    assert response.status_code == 401
