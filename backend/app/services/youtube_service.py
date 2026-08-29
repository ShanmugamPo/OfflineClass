"""YouTube URL validation, metadata lookup, and local download via yt-dlp.

This module wraps yt-dlp's Python API. It never performs network I/O from a
request handler directly — callers (Celery tasks) invoke these functions
off the request/response cycle.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.exceptions import ValidationError

logger = logging.getLogger(__name__)

_YOUTUBE_URL_RE = re.compile(
    r"^https?://(www\.|m\.)?(youtube\.com/(watch\?v=|shorts/|embed/)|youtu\.be/)[\w-]+",
    re.IGNORECASE,
)


@dataclass
class VideoMetadata:
    """Lightweight metadata about a YouTube video."""

    title: str
    duration: int | None
    thumbnail_url: str | None = None


def _looks_like_youtube_url(url: str) -> bool:
    return bool(_YOUTUBE_URL_RE.match(url.strip()))


def _get_yt_dlp():  # type: ignore[no-untyped-def]
    """Import yt_dlp lazily so the module can be imported without the
    dependency installed (e.g. during unrelated unit tests)."""

    try:
        import yt_dlp
    except ImportError as exc:  # pragma: no cover - environment guard
        raise ValidationError(
            "Video download is unavailable: yt-dlp is not installed"
        ) from exc
    return yt_dlp


def _extract_info(url: str, download: bool, dest_template: str | None = None) -> dict[str, Any]:
    yt_dlp = _get_yt_dlp()

    ydl_opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "logger": logging.getLogger("yt_dlp"),
    }
    if download:
        ydl_opts["format"] = "bestvideo+bestaudio/best"
        ydl_opts["merge_output_format"] = "mp4"
        if dest_template:
            ydl_opts["outtmpl"] = dest_template

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=download)
    except yt_dlp.utils.DownloadError as exc:
        message = str(exc)
        if "Private video" in message:
            raise ValidationError("This video is private") from exc
        if "Video unavailable" in message:
            raise ValidationError("This video is unavailable") from exc
        if "sign in" in message.lower():
            raise ValidationError("This video requires sign-in and cannot be processed") from exc
        raise ValidationError(f"Unable to process this YouTube URL: {message}") from exc

    if info is None:
        raise ValidationError("Unable to retrieve video information for this URL")

    return info


def validate_youtube_url(url: str) -> None:
    """Validate that `url` is a reachable, public, downloadable YouTube video.

    Raises ValidationError if the URL is malformed, private, unavailable, or
    otherwise cannot be processed.
    """

    if not url or not _looks_like_youtube_url(url):
        raise ValidationError("Not a valid YouTube URL")

    info = _extract_info(url, download=False)

    if info.get("is_live"):
        raise ValidationError("Live streams are not supported")
    if info.get("availability") in {"private", "premium_only", "subscriber_only", "needs_auth"}:
        raise ValidationError("This video is private or restricted and cannot be processed")


def get_video_metadata(url: str) -> VideoMetadata:
    """Fetch title/duration/thumbnail for a YouTube URL without downloading it.

    Raises ValidationError under the same conditions as validate_youtube_url.
    """

    info = _extract_info(url, download=False)
    return VideoMetadata(
        title=info.get("title") or "Untitled video",
        duration=int(info["duration"]) if info.get("duration") is not None else None,
        thumbnail_url=info.get("thumbnail"),
    )


def download_video(url: str, dest_path: str) -> str:
    """Download a YouTube video's audio+video to `dest_path` (local disk).

    `dest_path` should be a file path (without extension is fine — yt-dlp
    controls the container extension via merge_output_format). Returns the
    actual path written to disk.

    The caller is responsible for uploading the resulting file to S3; this
    function only performs the local download.
    """

    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    # yt-dlp appends its own extension; use a template with no extension
    # placeholder so we control the final filename deterministically.
    outtmpl = str(dest.with_suffix(""))  + ".%(ext)s"

    logger.info("Downloading video url=%s dest=%s", url, dest_path)
    info = _extract_info(url, download=True, dest_template=outtmpl)

    ext = info.get("ext", "mp4")
    downloaded_path = str(dest.with_suffix("")) + f".{ext}"

    if not Path(downloaded_path).exists():
        # Fall back to whatever yt-dlp actually reports it wrote.
        requested_downloads = info.get("requested_downloads") or []
        if requested_downloads and requested_downloads[0].get("filepath"):
            downloaded_path = requested_downloads[0]["filepath"]

    if not Path(downloaded_path).exists():
        raise ValidationError("Download completed but the output file could not be located")

    logger.info("Downloaded video url=%s -> %s", url, downloaded_path)
    return downloaded_path
