"""Unit tests for app.services.transcription_service.

faster-whisper is not installed in the test environment (by design - it's a
heavy optional dependency only needed by the real worker). We exercise the
"not installed" failure path directly, and simulate a successful/failing
model via a fake module injected into `sys.modules` for the rest.
"""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services import transcription_service
from app.services.transcription_service import TranscriptionError, transcribe_audio


@pytest.fixture(autouse=True)
def _reset_cached_model():
    """Ensure the module-level model cache never leaks between tests."""

    transcription_service._model = None
    yield
    transcription_service._model = None


def test_transcribe_audio_raises_when_faster_whisper_not_installed():
    # faster-whisper is intentionally absent from the test environment.
    assert "faster_whisper" not in sys.modules
    with pytest.raises(TranscriptionError, match="not installed"):
        transcribe_audio("some/file.mp4")


def _install_fake_faster_whisper(model_factory):
    fake_module = SimpleNamespace(WhisperModel=model_factory)
    sys.modules["faster_whisper"] = fake_module


def test_transcribe_audio_success_maps_segments(monkeypatch):
    segment_1 = SimpleNamespace(start=0.001, end=1.999, text=" hello ")
    segment_2 = SimpleNamespace(start=2.0, end=4.0, text="world")
    fake_info = SimpleNamespace(language="en")

    fake_model = MagicMock()
    fake_model.transcribe.return_value = ([segment_1, segment_2], fake_info)
    _install_fake_faster_whisper(MagicMock(return_value=fake_model))

    try:
        result = transcribe_audio("some/file.mp4")
    finally:
        del sys.modules["faster_whisper"]

    assert result.language == "en"
    assert result.full_text == "hello world"
    assert result.segments == [
        {"start": 0.0, "end": 2.0, "text": "hello"},
        {"start": 2.0, "end": 4.0, "text": "world"},
    ]


def test_transcribe_audio_wraps_model_errors():
    fake_model = MagicMock()
    fake_model.transcribe.side_effect = RuntimeError("boom")
    _install_fake_faster_whisper(MagicMock(return_value=fake_model))

    try:
        with pytest.raises(TranscriptionError, match="Failed to transcribe audio"):
            transcribe_audio("some/file.mp4")
    finally:
        del sys.modules["faster_whisper"]


def test_get_model_is_cached_across_calls():
    fake_model = MagicMock()
    factory = MagicMock(return_value=fake_model)
    _install_fake_faster_whisper(factory)

    try:
        first = transcription_service._get_model()
        second = transcription_service._get_model()
    finally:
        del sys.modules["faster_whisper"]

    assert first is second
    factory.assert_called_once()
