"""Cuts a raw sub-clip out of a source video using ffmpeg.

This module only shells out to the `ffmpeg` binary via `subprocess` with an
explicit argument list (never `shell=True`, never string-interpolated
shell commands) so that filesystem paths and numeric timestamps can never
be interpreted by a shell. It must only ever be invoked from a Celery task,
never inline in a FastAPI request handler.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)

_FFMPEG_TIMEOUT_SECONDS = 300


class ClipCuttingError(RuntimeError):
    """Raised when the source video is missing, ffmpeg is unavailable, or the
    ffmpeg process exits with a non-zero status."""


def cut_clip(source_video_path: str, start_time: float, end_time: float, dest_path: str) -> str:
    """Cut `[start_time, end_time)` out of `source_video_path` into `dest_path`.

    Uses a fast stream copy (`-c copy`) rather than re-encoding. Raises
    `ClipCuttingError` if the ffmpeg binary can't be found, the source file
    doesn't exist, the arguments are invalid, or ffmpeg exits non-zero.

    Returns the destination path on success.
    """

    if end_time <= start_time:
        raise ClipCuttingError(
            f"end_time ({end_time}) must be greater than start_time ({start_time})"
        )

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin is None:
        raise ClipCuttingError("ffmpeg binary not found on PATH")

    source = Path(source_video_path)
    if not source.is_file():
        raise ClipCuttingError(f"Source video not found: {source_video_path}")

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    # Explicit argument list — never shell=True — so start/end/paths can
    # never be interpreted as shell syntax regardless of their contents.
    args = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(source),
        "-ss",
        str(start_time),
        "-to",
        str(end_time),
        "-c",
        "copy",
        "-avoid_negative_ts",
        "make_zero",
        str(dest),
    ]

    logger.info(
        "Cutting clip: source=%s start=%s end=%s dest=%s",
        source_video_path,
        start_time,
        end_time,
        dest_path,
    )

    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=_FFMPEG_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ClipCuttingError(
            f"ffmpeg timed out after {_FFMPEG_TIMEOUT_SECONDS}s cutting {dest_path}"
        ) from exc
    except OSError as exc:
        raise ClipCuttingError(f"Failed to execute ffmpeg: {exc}") from exc

    if result.returncode != 0:
        logger.warning(
            "ffmpeg exited with code %s for %s: %s",
            result.returncode,
            dest_path,
            result.stderr[-2000:] if result.stderr else "",
        )
        raise ClipCuttingError(
            f"ffmpeg exited with code {result.returncode} while cutting {dest_path}: "
            f"{(result.stderr or '')[-500:]}"
        )

    if not dest.is_file() or dest.stat().st_size == 0:
        raise ClipCuttingError(f"ffmpeg reported success but output is missing/empty: {dest_path}")

    return str(dest)
