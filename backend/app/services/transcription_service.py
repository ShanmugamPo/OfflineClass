"""Audio transcription via faster-whisper.

The model size is configurable via the WHISPER_MODEL_SIZE env var (default
"base"). The model is loaded lazily and cached at module scope so a single
worker process only pays the load cost once.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any

from app.exceptions import AppException

logger = logging.getLogger(__name__)

WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "base")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

_model: Any = None


class TranscriptionError(AppException):
    """Raised when audio transcription fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, "TRANSCRIPTION_ERROR", 500)


@dataclass
class TranscriptionResult:
    """Output of a transcription run."""

    language: str | None
    full_text: str
    segments: list[dict[str, Any]] = field(default_factory=list)


def _get_model() -> Any:
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:  # pragma: no cover - environment guard
            raise TranscriptionError(
                "Transcription is unavailable: faster-whisper is not installed"
            ) from exc

        logger.info(
            "Loading whisper model size=%s device=%s compute_type=%s",
            WHISPER_MODEL_SIZE,
            WHISPER_DEVICE,
            WHISPER_COMPUTE_TYPE,
        )
        _model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
        )
    return _model


def transcribe_audio(file_path: str) -> TranscriptionResult:
    """Transcribe the audio/video file at `file_path`.

    Returns a TranscriptionResult with timestamped segments and the full
    concatenated transcript text. Raises TranscriptionError on failure.
    """

    model = _get_model()

    try:
        segments_iter, info = model.transcribe(file_path, vad_filter=True)
    except Exception as exc:
        logger.exception("Transcription failed for %s", file_path)
        raise TranscriptionError(f"Failed to transcribe audio: {exc}") from exc

    segments: list[dict[str, Any]] = []
    text_parts: list[str] = []

    for segment in segments_iter:
        segment_text = segment.text.strip()
        segments.append(
            {
                "start": round(float(segment.start), 2),
                "end": round(float(segment.end), 2),
                "text": segment_text,
            }
        )
        text_parts.append(segment_text)

    full_text = " ".join(text_parts).strip()
    language = getattr(info, "language", None)

    logger.info(
        "Transcribed %s: language=%s segments=%d chars=%d",
        file_path,
        language,
        len(segments),
        len(full_text),
    )

    return TranscriptionResult(language=language, full_text=full_text, segments=segments)
