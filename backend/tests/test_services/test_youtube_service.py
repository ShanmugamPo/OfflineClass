"""Unit tests for app.services.youtube_service.

`_extract_info` (the thin wrapper around yt-dlp) is always mocked - this
suite never invokes yt-dlp or performs real network I/O.
"""

from unittest.mock import patch

import pytest

from app.exceptions import ValidationError
from app.services import youtube_service


def test_looks_like_youtube_url_accepts_watch_url():
    assert youtube_service._looks_like_youtube_url("https://www.youtube.com/watch?v=abc123")


def test_looks_like_youtube_url_accepts_short_url():
    assert youtube_service._looks_like_youtube_url("https://youtu.be/abc123")


def test_looks_like_youtube_url_rejects_other_domains():
    assert not youtube_service._looks_like_youtube_url("https://example.com/watch?v=abc123")


def test_validate_youtube_url_rejects_malformed_url():
    with pytest.raises(ValidationError):
        youtube_service.validate_youtube_url("not-a-url")


def test_validate_youtube_url_rejects_empty_string():
    with pytest.raises(ValidationError):
        youtube_service.validate_youtube_url("")


def test_validate_youtube_url_rejects_live_stream():
    with patch.object(youtube_service, "_extract_info", return_value={"is_live": True}):
        with pytest.raises(ValidationError, match="Live streams"):
            youtube_service.validate_youtube_url("https://www.youtube.com/watch?v=abc123")


def test_validate_youtube_url_rejects_private_video():
    with patch.object(
        youtube_service, "_extract_info", return_value={"is_live": False, "availability": "private"}
    ):
        with pytest.raises(ValidationError, match="private or restricted"):
            youtube_service.validate_youtube_url("https://www.youtube.com/watch?v=abc123")


def test_validate_youtube_url_accepts_public_video():
    with patch.object(
        youtube_service, "_extract_info", return_value={"is_live": False, "availability": "public"}
    ):
        youtube_service.validate_youtube_url("https://www.youtube.com/watch?v=abc123")


def test_get_video_metadata_maps_fields():
    info = {"title": "My Video", "duration": 125, "thumbnail": "https://img.example.com/t.jpg"}
    with patch.object(youtube_service, "_extract_info", return_value=info):
        metadata = youtube_service.get_video_metadata("https://www.youtube.com/watch?v=abc123")

    assert metadata.title == "My Video"
    assert metadata.duration == 125
    assert metadata.thumbnail_url == "https://img.example.com/t.jpg"


def test_get_video_metadata_defaults_title_when_missing():
    with patch.object(youtube_service, "_extract_info", return_value={}):
        metadata = youtube_service.get_video_metadata("https://www.youtube.com/watch?v=abc123")

    assert metadata.title == "Untitled video"
    assert metadata.duration is None


def test_download_video_returns_downloaded_path(tmp_path):
    dest = tmp_path / "source"
    expected_path = tmp_path / "source.mp4"
    expected_path.write_bytes(b"video bytes")

    with patch.object(youtube_service, "_extract_info", return_value={"ext": "mp4"}):
        result = youtube_service.download_video("https://www.youtube.com/watch?v=abc123", str(dest))

    assert result == str(expected_path)


def test_download_video_falls_back_to_requested_downloads(tmp_path):
    dest = tmp_path / "source"
    actual_path = tmp_path / "actual.webm"
    actual_path.write_bytes(b"video bytes")

    info = {"ext": "mp4", "requested_downloads": [{"filepath": str(actual_path)}]}
    with patch.object(youtube_service, "_extract_info", return_value=info):
        result = youtube_service.download_video("https://www.youtube.com/watch?v=abc123", str(dest))

    assert result == str(actual_path)


def test_download_video_raises_when_output_cannot_be_located(tmp_path):
    dest = tmp_path / "source"

    with patch.object(youtube_service, "_extract_info", return_value={"ext": "mp4"}):
        with pytest.raises(ValidationError, match="could not be located"):
            youtube_service.download_video("https://www.youtube.com/watch?v=abc123", str(dest))
