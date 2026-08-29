"""Unit tests for app.services.clip_cutting_service.

`subprocess.run` and `shutil.which` are always mocked - no real ffmpeg
binary is invoked.
"""

import subprocess
from unittest.mock import patch

import pytest

from app.services.clip_cutting_service import ClipCuttingError, cut_clip


def test_cut_clip_rejects_invalid_time_range(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")

    with pytest.raises(ClipCuttingError):
        cut_clip(str(source), start_time=10.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))


def test_cut_clip_raises_when_ffmpeg_missing(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")

    with patch("app.services.clip_cutting_service.shutil.which", return_value=None):
        with pytest.raises(ClipCuttingError, match="ffmpeg binary not found"):
            cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))


def test_cut_clip_raises_when_source_missing(tmp_path):
    with patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"):
        with pytest.raises(ClipCuttingError, match="Source video not found"):
            cut_clip(
                str(tmp_path / "missing.mp4"),
                start_time=0.0,
                end_time=5.0,
                dest_path=str(tmp_path / "out.mp4"),
            )


def test_cut_clip_success_writes_output(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")
    dest = tmp_path / "out.mp4"

    def fake_run(args, **kwargs):
        dest.write_bytes(b"cut output")
        return subprocess.CompletedProcess(args=args, returncode=0, stdout="", stderr="")

    with (
        patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"),
        patch("app.services.clip_cutting_service.subprocess.run", side_effect=fake_run),
    ):
        result = cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(dest))

    assert result == str(dest)
    assert dest.read_bytes() == b"cut output"


def test_cut_clip_raises_on_nonzero_exit(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")
    completed = subprocess.CompletedProcess(args=["ffmpeg"], returncode=1, stdout="", stderr="bad args")

    with (
        patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"),
        patch("app.services.clip_cutting_service.subprocess.run", return_value=completed),
    ):
        with pytest.raises(ClipCuttingError, match="exited with code 1"):
            cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))


def test_cut_clip_raises_when_output_missing_after_success(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")
    completed = subprocess.CompletedProcess(args=["ffmpeg"], returncode=0, stdout="", stderr="")

    with (
        patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"),
        patch("app.services.clip_cutting_service.subprocess.run", return_value=completed),
    ):
        with pytest.raises(ClipCuttingError, match="output is missing/empty"):
            cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))


def test_cut_clip_raises_on_timeout(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")

    with (
        patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"),
        patch(
            "app.services.clip_cutting_service.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="ffmpeg", timeout=300),
        ),
    ):
        with pytest.raises(ClipCuttingError, match="timed out"):
            cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))


def test_cut_clip_raises_on_os_error(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"fake video")

    with (
        patch("app.services.clip_cutting_service.shutil.which", return_value="/usr/bin/ffmpeg"),
        patch("app.services.clip_cutting_service.subprocess.run", side_effect=OSError("no exec")),
    ):
        with pytest.raises(ClipCuttingError, match="Failed to execute ffmpeg"):
            cut_clip(str(source), start_time=0.0, end_time=5.0, dest_path=str(tmp_path / "out.mp4"))
