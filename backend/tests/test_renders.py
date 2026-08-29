"""Tests for /api/v1/renders and POST /api/v1/clips/{id}/render.

`render_clip_task.delay` and `generate_presigned_url` are always mocked -
this suite never invokes ffmpeg or a real S3-compatible endpoint.
"""

from unittest.mock import patch

from app.models import Clip, ClipStatus, RenderJob, RenderJobStatus, VideoJob, VideoJobStatus

API = "/api/v1"


def _make_clip(db_session, user, **overrides) -> Clip:
    job = VideoJob(
        user_id=user.id,
        youtube_url="https://youtube.com/watch?v=abc123",
        status=VideoJobStatus.downloaded,
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    defaults = dict(
        video_job_id=job.id,
        start_time=0.0,
        end_time=30.0,
        title="A candidate clip",
        status=ClipStatus.ready,
        rendered_file_path="clips/1/1.mp4",
    )
    defaults.update(overrides)
    clip = Clip(**defaults)
    db_session.add(clip)
    db_session.commit()
    db_session.refresh(clip)
    return clip


def _make_render_job(db_session, clip, **overrides) -> RenderJob:
    defaults = dict(clip_id=clip.id, style_preset="default", status=RenderJobStatus.queued)
    defaults.update(overrides)
    job = RenderJob(**defaults)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)
    return job


def test_create_render_job_enqueues_task(client, auth_headers, test_user, db_session):
    clip = _make_clip(db_session, test_user)

    with patch("app.routers.renders.render_clip_task.delay") as mock_delay:
        response = client.post(
            f"{API}/clips/{clip.id}/render",
            headers=auth_headers,
            json={"style_preset": "bold"},
        )

    assert response.status_code == 201
    body = response.json()
    assert body["clip_id"] == clip.id
    assert body["style_preset"] == "bold"
    assert body["status"] == "queued"
    mock_delay.assert_called_once_with(body["id"])


def test_create_render_job_404_for_missing_clip(client, auth_headers):
    with patch("app.routers.renders.render_clip_task.delay") as mock_delay:
        response = client.post(f"{API}/clips/999999/render", headers=auth_headers, json={})

    assert response.status_code == 404
    mock_delay.assert_not_called()


def test_create_render_job_requires_authentication(client, test_user, db_session):
    clip = _make_clip(db_session, test_user)
    response = client.post(f"{API}/clips/{clip.id}/render", json={})
    assert response.status_code == 401


def test_get_render_job_status(client, auth_headers, test_user, db_session):
    clip = _make_clip(db_session, test_user)
    render_job = _make_render_job(db_session, clip)

    response = client.get(f"{API}/renders/{render_job.id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == render_job.id


def test_get_render_job_404_for_missing_job(client, auth_headers):
    response = client.get(f"{API}/renders/999999", headers=auth_headers)
    assert response.status_code == 404


def test_download_render_redirects_to_presigned_url(client, auth_headers, test_user, db_session):
    clip = _make_clip(db_session, test_user)
    render_job = _make_render_job(
        db_session, clip, status=RenderJobStatus.done, output_file_path="renders/1/1.mp4"
    )

    with patch(
        "app.routers.renders.generate_presigned_url",
        return_value="https://s3.example.com/renders/1/1.mp4?sig=abc",
    ) as mock_presign:
        response = client.get(
            f"{API}/renders/{render_job.id}/download",
            headers=auth_headers,
            follow_redirects=False,
        )

    assert response.status_code == 307
    assert response.headers["location"] == "https://s3.example.com/renders/1/1.mp4?sig=abc"
    mock_presign.assert_called_once_with("renders/1/1.mp4")


def test_download_render_404_when_not_done(client, auth_headers, test_user, db_session):
    clip = _make_clip(db_session, test_user)
    render_job = _make_render_job(db_session, clip, status=RenderJobStatus.rendering)

    response = client.get(f"{API}/renders/{render_job.id}/download", headers=auth_headers)
    assert response.status_code == 404


def test_download_render_404_for_missing_job(client, auth_headers):
    response = client.get(f"{API}/renders/999999/download", headers=auth_headers)
    assert response.status_code == 404
