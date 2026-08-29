"""Unit tests for app.services.render_service's pure-logic helpers.

None of these tests invoke a real ffmpeg/ffprobe binary: `subprocess.run` is
mocked wherever `_run`/`_probe_duration` is exercised.
"""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from app.services import render_service


def test_format_srt_timestamp_basic():
    assert render_service._format_srt_timestamp(0.0) == "00:00:00,000"
    assert render_service._format_srt_timestamp(61.5) == "00:01:01,500"
    assert render_service._format_srt_timestamp(3661.234) == "01:01:01,234"


def test_format_srt_timestamp_clamps_negative_to_zero():
    assert render_service._format_srt_timestamp(-5.0) == "00:00:00,000"


def test_write_srt_skips_blank_text(tmp_path):
    segments = [
        {"start": 0.0, "end": 1.0, "text": "Hello"},
        {"start": 1.0, "end": 2.0, "text": "   "},
        {"start": 2.0, "end": 3.0, "text": "World"},
    ]
    dest = tmp_path / "out.srt"

    render_service._write_srt(segments, dest)

    content = dest.read_text(encoding="utf-8")
    assert "Hello" in content
    assert "World" in content
    # Only two non-blank blocks should have been written.
    assert content.count("-->") == 2


def test_escape_filter_path_escapes_colons_and_quotes():
    path = Path("C:/videos/it's a clip.srt")
    escaped = render_service._escape_filter_path(path)
    assert escaped == "C\\:/videos/it\\'s a clip.srt"


def test_list_broll_assets_filters_by_extension(tmp_path):
    (tmp_path / "b.mp4").write_bytes(b"")
    (tmp_path / "a.mov").write_bytes(b"")
    (tmp_path / "notes.txt").write_bytes(b"")

    assets = render_service.list_broll_assets(tmp_path)

    assert [p.name for p in assets] == ["a.mov", "b.mp4"]


def test_list_broll_assets_missing_directory_returns_empty(tmp_path):
    missing = tmp_path / "does-not-exist"
    assert render_service.list_broll_assets(missing) == []


def test_select_broll_windows_no_assets_returns_empty():
    windows = render_service._select_broll_windows(duration=60.0, captions_segments=[], broll_assets=[])
    assert windows == []


def test_select_broll_windows_zero_duration_returns_empty(tmp_path):
    asset = tmp_path / "a.mp4"
    asset.write_bytes(b"")
    windows = render_service._select_broll_windows(duration=0.0, captions_segments=[], broll_assets=[asset])
    assert windows == []


def test_select_broll_windows_spreads_across_clip(tmp_path):
    asset1 = tmp_path / "a.mp4"
    asset2 = tmp_path / "b.mp4"
    asset1.write_bytes(b"")
    asset2.write_bytes(b"")

    windows = render_service._select_broll_windows(
        duration=60.0, captions_segments=[], broll_assets=[asset1, asset2], max_windows=2, window_duration=3.0
    )

    assert len(windows) == 2
    for start, end, asset in windows:
        assert end > start
        assert asset in (asset1, asset2)
    # Windows should not overlap the very start/end of the clip.
    assert windows[0][0] >= 0.0
    assert windows[-1][1] <= 60.0


def test_build_filter_complex_without_broll_includes_subtitles():
    graph, output_label = render_service._build_filter_complex(
        broll_windows=[], srt_path=Path("/tmp/captions.srt"), style_preset="default"
    )

    assert output_label == "vout"
    assert "subtitles=" in graph
    assert "overlay" not in graph


def test_build_filter_complex_with_broll_adds_overlay_filters(tmp_path):
    asset = tmp_path / "a.mp4"
    asset.write_bytes(b"")
    windows = [(1.0, 4.0, asset)]

    graph, output_label = render_service._build_filter_complex(
        broll_windows=windows, srt_path=Path("/tmp/captions.srt"), style_preset="bold"
    )

    assert output_label == "vout"
    assert "overlay" in graph
    assert "enable='between(t,1.000,4.000)'" in graph


def test_build_filter_complex_unknown_style_falls_back_to_default():
    graph, _ = render_service._build_filter_complex(
        broll_windows=[], srt_path=Path("/tmp/captions.srt"), style_preset="does-not-exist"
    )
    assert render_service.STYLE_PRESETS["default"] in graph


def test_run_raises_render_error_on_nonzero_exit():
    completed = subprocess.CompletedProcess(args=["ffmpeg"], returncode=1, stdout="", stderr="boom")
    with patch("app.services.render_service.subprocess.run", return_value=completed):
        with pytest.raises(render_service.RenderError):
            render_service._run(["ffmpeg", "-version"])


def test_run_returns_completed_process_on_success():
    completed = subprocess.CompletedProcess(args=["ffmpeg"], returncode=0, stdout="ok", stderr="")
    with patch("app.services.render_service.subprocess.run", return_value=completed):
        result = render_service._run(["ffmpeg", "-version"])
    assert result.stdout == "ok"


def test_probe_duration_parses_ffprobe_stdout():
    completed = subprocess.CompletedProcess(args=["ffprobe"], returncode=0, stdout="12.34\n", stderr="")
    with patch("app.services.render_service.subprocess.run", return_value=completed):
        duration = render_service._probe_duration(Path("/tmp/clip.mp4"))
    assert duration == 12.34


def test_probe_duration_raises_render_error_on_unparseable_output():
    completed = subprocess.CompletedProcess(args=["ffprobe"], returncode=0, stdout="not-a-number", stderr="")
    with patch("app.services.render_service.subprocess.run", return_value=completed):
        with pytest.raises(render_service.RenderError):
            render_service._probe_duration(Path("/tmp/clip.mp4"))


def test_render_short_raises_file_not_found_for_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        render_service.render_short(
            source_clip_path=str(tmp_path / "missing.mp4"),
            dest_path=str(tmp_path / "out.mp4"),
            style_preset="default",
            captions_segments=[],
        )
