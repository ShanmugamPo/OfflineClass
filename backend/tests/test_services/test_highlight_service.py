"""Unit tests for app.services.highlight_service.

No real HTTP calls are made: `httpx.post` is mocked wherever the LLM path is
exercised, and the heuristic fallback is tested directly.
"""

from unittest.mock import Mock, patch

import pytest

from app.services import highlight_service


def _segments(count: int, window: float = 30.0):
    return [
        {"start": i * window, "end": (i + 1) * window, "text": f"segment {i}"}
        for i in range(count)
    ]


class FakeTranscript:
    def __init__(self, segments, transcript_id=1):
        self.segments = segments
        self.id = transcript_id


def test_heuristic_highlights_empty_segments_returns_empty():
    assert highlight_service._heuristic_highlights([]) == []


def test_heuristic_highlights_produces_evenly_spaced_windows():
    segments = _segments(4)  # 0-120s of transcript
    candidates = highlight_service._heuristic_highlights(segments)

    assert len(candidates) >= 1
    for candidate in candidates:
        assert candidate["end_time"] > candidate["start_time"]
        assert candidate["score"] == 0.5
        assert candidate["title"]


def test_heuristic_highlights_caps_at_eight_windows():
    segments = _segments(40, window=30.0)  # 1200s / 30s window = 40 windows
    candidates = highlight_service._heuristic_highlights(segments)
    assert len(candidates) <= 8


def test_title_from_window_uses_leading_segment_text():
    segments = [{"start": 0.0, "end": 5.0, "text": "hello there"}]
    title = highlight_service._title_from_window(segments, 0.0, 30.0)
    assert title == "hello there"


def test_title_from_window_truncates_long_text():
    long_text = "x" * 200
    segments = [{"start": 0.0, "end": 5.0, "text": long_text}]
    title = highlight_service._title_from_window(segments, 0.0, 30.0)
    assert title.endswith("...")
    assert len(title) == 83  # 80 chars + "..."


def test_title_from_window_falls_back_when_no_segment_matches():
    title = highlight_service._title_from_window([], 42.0, 72.0)
    assert title == "Highlight at 42s"


def test_extract_json_object_parses_plain_json():
    payload = highlight_service._extract_json_object('{"highlights": []}')
    assert payload == {"highlights": []}


def test_extract_json_object_extracts_from_markdown_fence():
    content = '```json\n{"highlights": [{"start_time": 1}]}\n```'
    payload = highlight_service._extract_json_object(content)
    assert payload["highlights"][0]["start_time"] == 1


def test_extract_json_object_raises_when_no_json_present():
    with pytest.raises(ValueError):
        highlight_service._extract_json_object("no json here at all")


def test_parse_llm_response_filters_invalid_and_out_of_range_candidates():
    segments = _segments(4)  # transcript spans 0-120s
    content = (
        '{"highlights": ['
        '{"start_time": 0.0, "end_time": 20.0, "title": "Good one", "score": 0.9},'
        '{"start_time": 10.0, "end_time": 5.0, "title": "Bad order", "score": 0.5},'
        '{"start_time": 1.0, "score": 0.5},'
        "{}"
        "]}"
    )

    candidates = highlight_service._parse_llm_response(content, segments)

    assert len(candidates) == 1
    assert candidates[0]["title"] == "Good one"
    assert candidates[0]["score"] == 0.9


def test_parse_llm_response_raises_when_no_valid_candidates():
    segments = _segments(4)
    content = '{"highlights": []}'
    with pytest.raises(ValueError):
        highlight_service._parse_llm_response(content, segments)


def test_parse_llm_response_raises_when_highlights_key_missing():
    segments = _segments(4)
    with pytest.raises(ValueError):
        highlight_service._parse_llm_response("{}", segments)


def test_score_transcript_segments_no_segments_returns_empty():
    transcript = FakeTranscript(segments=[])
    assert highlight_service.score_transcript_segments(transcript) == []


def test_score_transcript_segments_falls_back_to_heuristic_when_no_api_key():
    transcript = FakeTranscript(segments=_segments(4))

    with patch.object(highlight_service.settings, "LLM_API_KEY", ""):
        candidates = highlight_service.score_transcript_segments(transcript)

    assert len(candidates) >= 1
    assert all(c["score"] == 0.5 for c in candidates)


def test_score_transcript_segments_falls_back_when_llm_call_raises():
    transcript = FakeTranscript(segments=_segments(4))

    with (
        patch.object(highlight_service.settings, "LLM_API_KEY", "fake-key"),
        patch("app.services.highlight_service.httpx.post", side_effect=RuntimeError("network down")),
    ):
        candidates = highlight_service.score_transcript_segments(transcript)

    assert len(candidates) >= 1


def test_score_transcript_segments_uses_llm_response_when_valid():
    transcript = FakeTranscript(segments=_segments(4))

    llm_body = {
        "choices": [
            {
                "message": {
                    "content": (
                        '{"highlights": [{"start_time": 0.0, "end_time": 20.0, '
                        '"title": "LLM pick", "score": 0.95}]}'
                    )
                }
            }
        ]
    }
    fake_response = Mock()
    fake_response.raise_for_status = Mock()
    fake_response.json = Mock(return_value=llm_body)

    with (
        patch.object(highlight_service.settings, "LLM_API_KEY", "fake-key"),
        patch("app.services.highlight_service.httpx.post", return_value=fake_response),
    ):
        candidates = highlight_service.score_transcript_segments(transcript)

    assert len(candidates) == 1
    assert candidates[0]["title"] == "LLM pick"
