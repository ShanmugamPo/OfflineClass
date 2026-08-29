"""Render pipeline: 9:16 reframe, burned-in captions, and MVP B-roll cutaways.

This module shells out to `ffmpeg`/`ffprobe` via `subprocess` with explicit
argument lists (never `shell=True`). It must never be called synchronously
from a request handler — it is invoked exclusively from the Celery task in
`app.workers.render_tasks`.

Captions are burned in by rendering the relevant transcript segments to a
temporary `.srt` file and applying them with ffmpeg's `subtitles=` filter
(this was chosen over per-word `drawtext` because it handles wrapping,
timing, and styling far more robustly).

B-roll (MVP): a simple picture-in-picture cutaway. Files placed in
`backend/assets/broll/` are used, in filename order, as short overlays
during 1-2 fixed windows within the clip. This is intentionally naive —
richer, AI-driven B-roll selection (matching cutaway footage to caption
content/semantics) is a post-MVP enhancement. The mechanism (asset
discovery, filter wiring, per-window asset assignment) is fully wired up
here so that a smarter selector can simply replace `_select_broll_windows`.
"""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Directory scanned for MVP B-roll assets (backend/assets/broll/).
BROLL_DIR = Path(__file__).resolve().parents[2] / "assets" / "broll"
BROLL_EXTENSIONS = (".mp4", ".mov", ".mkv", ".webm")

# Output frame size for the 9:16 reframe.
TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920

# Subtitle styling presets, keyed by RenderJob.style_preset. ASS `force_style`
# override string passed to the ffmpeg `subtitles` filter.
STYLE_PRESETS: dict[str, str] = {
    "default": (
        "FontName=Arial,FontSize=22,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=3,Outline=2,Shadow=0,"
        "Alignment=2,MarginV=90"
    ),
    "bold": (
        "FontName=Arial Black,FontSize=26,Bold=1,PrimaryColour=&H0000FFFF,"
        "OutlineColour=&H00000000,BorderStyle=3,Outline=3,Shadow=0,"
        "Alignment=2,MarginV=90"
    ),
    "minimal": (
        "FontName=Arial,FontSize=20,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=1,Outline=1,Shadow=1,"
        "Alignment=2,MarginV=70"
    ),
}
DEFAULT_STYLE_PRESET = "default"


class RenderError(RuntimeError):
    """Raised when ffmpeg/ffprobe fails during rendering."""


def render_short(
    source_clip_path: str,
    dest_path: str,
    style_preset: str | None,
    captions_segments: list[dict[str, Any]],
) -> None:
    """Render a styled 9:16 short with burned-in captions and B-roll cutaways.

    Args:
        source_clip_path: Local path to the already-trimmed source clip
            (i.e. the Clip's own footage, not the full-length source video).
        dest_path: Local path the final rendered .mp4 should be written to.
            Parent directories are created if missing.
        style_preset: Key into STYLE_PRESETS; unknown/None falls back to
            DEFAULT_STYLE_PRESET.
        captions_segments: Transcript segments relative to the *clip's own*
            timeline (i.e. already offset so that 0.0 == clip start), each
            shaped as {"start": float, "end": float, "text": str}.

    Raises:
        FileNotFoundError: source_clip_path does not exist.
        RenderError: ffmpeg/ffprobe invocation failed.
    """

    src = Path(source_clip_path)
    if not src.is_file():
        raise FileNotFoundError(f"Source clip not found: {source_clip_path}")

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    duration = _probe_duration(src)
    broll_assets = list_broll_assets()
    broll_windows = _select_broll_windows(duration, captions_segments, broll_assets)

    with tempfile.TemporaryDirectory(prefix="tharunam_render_") as tmp_dir:
        srt_path = Path(tmp_dir) / "captions.srt"
        _write_srt(captions_segments, srt_path)

        inputs: list[str] = ["-i", str(src)]
        for _start, _end, asset_path in broll_windows:
            inputs.extend(["-i", str(asset_path)])

        filter_complex, video_label = _build_filter_complex(
            broll_windows, srt_path, style_preset
        )

        cmd = [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            f"[{video_label}]",
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        _run(cmd)

    logger.info("Rendered short: %s -> %s (preset=%s)", source_clip_path, dest_path, style_preset)


def list_broll_assets(broll_dir: Path | None = None) -> list[Path]:
    """List configured B-roll asset files, sorted for deterministic selection.

    MVP: a flat local directory. Swappable for a DB-backed / tagged asset
    catalog later without changing the render_short call sites.
    """

    directory = broll_dir or BROLL_DIR
    if not directory.is_dir():
        logger.warning("B-roll asset directory not found: %s", directory)
        return []

    assets = sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in BROLL_EXTENSIONS
    )
    return assets


def _select_broll_windows(
    duration: float,
    captions_segments: list[dict[str, Any]],
    broll_assets: list[Path],
    max_windows: int = 2,
    window_duration: float = 3.0,
) -> list[tuple[float, float, Path]]:
    """Pick 0-2 fixed time windows to overlay B-roll cutaways during.

    MVP heuristic: evenly spread `max_windows` windows across the usable
    middle portion of the clip (avoiding the first/last second), cycling
    through available assets. `captions_segments` is accepted but unused for
    now — it is threaded through so a future content-aware selector (e.g.
    picking windows that align with specific caption text, or skipping
    B-roll during high-motion talking segments) can be dropped in here
    without touching any call sites.
    """

    if not broll_assets or duration <= 0:
        return []

    num_windows = min(max_windows, len(broll_assets))
    win_len = min(window_duration, max(duration / 4, 0.5))

    usable_start = min(1.0, duration * 0.1)
    usable_end = max(duration - win_len - 1.0, usable_start)
    if usable_end <= usable_start:
        return []

    step = (usable_end - usable_start) / num_windows if num_windows > 1 else 0.0

    windows: list[tuple[float, float, Path]] = []
    for i in range(num_windows):
        start = usable_start + i * step
        end = min(start + win_len, duration)
        if end <= start:
            continue
        windows.append((start, end, broll_assets[i % len(broll_assets)]))
    return windows


def _build_filter_complex(
    broll_windows: list[tuple[float, float, Path]],
    srt_path: Path,
    style_preset: str | None,
) -> tuple[str, str]:
    """Build the ffmpeg -filter_complex graph string. Returns (graph, output_label)."""

    filters = [
        (
            f"[0:v]scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={TARGET_WIDTH}:{TARGET_HEIGHT},setsar=1[base]"
        )
    ]
    current = "base"

    for idx, (start, end, _asset) in enumerate(broll_windows, start=1):
        pip_label = f"pip{idx}"
        overlay_label = f"ov{idx}"
        # Picture-in-picture: broll scaled down, anchored bottom-right, only
        # visible during its assigned window. A future "full-screen cutaway"
        # mode would instead scale the broll to full frame and skip the
        # overlay (replacing `current` outright) for that window.
        filters.append(f"[{idx}:v]scale=360:640[{pip_label}]")
        filters.append(
            f"[{current}][{pip_label}]overlay=W-w-40:H-h-40:"
            f"enable='between(t,{start:.3f},{end:.3f})'[{overlay_label}]"
        )
        current = overlay_label

    style = STYLE_PRESETS.get(style_preset or DEFAULT_STYLE_PRESET, STYLE_PRESETS[DEFAULT_STYLE_PRESET])
    escaped_srt = _escape_filter_path(srt_path)
    filters.append(f"[{current}]subtitles='{escaped_srt}':force_style='{style}'[vout]")

    return ";".join(filters), "vout"


def _escape_filter_path(path: Path) -> str:
    """Escape a filesystem path for safe use inside an ffmpeg filter argument."""

    text = str(path).replace("\\", "/")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\\'")
    return text


def _write_srt(segments: list[dict[str, Any]], path: Path) -> None:
    """Write transcript segments (relative to clip start) as an .srt file."""

    blocks: list[str] = []
    for i, seg in enumerate(segments, start=1):
        start = _format_srt_timestamp(float(seg.get("start", 0.0)))
        end = _format_srt_timestamp(float(seg.get("end", 0.0)))
        text = str(seg.get("text", "")).strip()
        if not text:
            continue
        blocks.append(f"{i}\n{start} --> {end}\n{text}\n")
    path.write_text("\n".join(blocks), encoding="utf-8")


def _format_srt_timestamp(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    total_ms = round(seconds * 1000)
    hours, rem_ms = divmod(total_ms, 3_600_000)
    minutes, rem_ms = divmod(rem_ms, 60_000)
    secs, ms = divmod(rem_ms, 1_000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _probe_duration(path: Path) -> float:
    """Return media duration in seconds via ffprobe."""

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = _run(cmd)
    try:
        return float(result.stdout.strip())
    except ValueError as exc:
        raise RenderError(f"Could not parse ffprobe duration output for {path}: {result.stdout!r}") from exc


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Run an ffmpeg/ffprobe command with an explicit arg list (never shell=True)."""

    logger.debug("Running command: %s", " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        logger.error("Command failed (%s): %s", cmd[0], result.stderr[-4000:])
        raise RenderError(f"{cmd[0]} failed with exit code {result.returncode}: {result.stderr[-2000:]}")
    return result
