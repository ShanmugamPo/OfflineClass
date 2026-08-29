"""LLM-driven highlight detection over a video's transcript.

Given a `Transcript` (a list of timestamped segments), this module asks an
LLM to identify the most highlight-worthy moments to turn into short-form
clips, and falls back to a simple heuristic if the LLM call or its response
parsing fails.

LLM provider assumption
------------------------
This module talks to an OpenAI-compatible "chat completions" HTTP endpoint
(e.g. OpenAI itself, or a self-hosted/compatible gateway) using `httpx`
rather than a vendor SDK, to keep the dependency footprint small and the
provider swappable via configuration alone:

    LLM_API_KEY   -- bearer token sent as `Authorization: Bearer <key>`
                     (from app.config.settings.LLM_API_KEY)
    LLM_BASE_URL  -- base URL of the OpenAI-compatible API, defaulting to
                     "https://api.openai.com/v1" if not overridden via the
                     LLM_BASE_URL env var (read directly here since it is
                     not yet declared on Settings)
    LLM_MODEL     -- chat model name, defaulting to "gpt-4o-mini"

If LLM_API_KEY is unset, or the request/parse fails for any reason, we log
a warning and fall back to evenly-spaced 30 second windows so the pipeline
never hard-fails on a flaky/unconfigured LLM provider.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, TypedDict

import httpx

from app.config import settings
from app.models.transcript import Transcript

logger = logging.getLogger(__name__)

_DEFAULT_LLM_BASE_URL = "https://api.openai.com/v1"
_DEFAULT_LLM_MODEL = "gpt-4o-mini"

_MIN_CLIP_SECONDS = 15.0
_MAX_CLIP_SECONDS = 60.0
_FALLBACK_WINDOW_SECONDS = 30.0
_REQUEST_TIMEOUT_SECONDS = 60.0


class HighlightCandidate(TypedDict):
    """A single candidate highlight window produced from a transcript."""

    start_time: float
    end_time: float
    title: str
    score: float


def score_transcript_segments(transcript: Transcript) -> list[HighlightCandidate]:
    """Identify 5-8 self-contained highlight-worthy moments from a transcript.

    Attempts a real LLM call against an OpenAI-compatible chat completions
    endpoint first; if that call fails outright, returns a non-JSON/garbage
    response, or the response can't be parsed into valid candidates, falls
    back to a simple heuristic (evenly spaced 30s windows) and logs a
    warning so the failure is visible without breaking the clip pipeline.
    """

    segments = transcript.segments or []
    if not segments:
        logger.warning(
            "Transcript %s has no segments; cannot score highlights", transcript.id
        )
        return []

    try:
        candidates = _score_via_llm(segments)
        if candidates:
            return candidates
        logger.warning(
            "LLM highlight scoring returned no usable candidates for transcript %s; "
            "falling back to heuristic",
            transcript.id,
        )
    except Exception:
        logger.warning(
            "LLM highlight scoring failed for transcript %s; falling back to heuristic",
            transcript.id,
            exc_info=True,
        )

    return _heuristic_highlights(segments)


def _score_via_llm(segments: list[dict[str, Any]]) -> list[HighlightCandidate]:
    """Call an OpenAI-compatible chat completions endpoint to score highlights.

    Raises on any failure (missing API key, network error, non-2xx response,
    or an unparseable body) so the caller can fall back to the heuristic.
    """

    if not settings.LLM_API_KEY:
        raise RuntimeError("LLM_API_KEY is not configured")

    base_url = os.getenv("LLM_BASE_URL", _DEFAULT_LLM_BASE_URL).rstrip("/")
    model = os.getenv("LLM_MODEL", _DEFAULT_LLM_MODEL)

    transcript_text = _render_transcript_for_prompt(segments)
    prompt = _build_prompt(transcript_text)

    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an expert short-form video editor. You respond with "
                        "strict JSON only, no prose, no markdown fences."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        },
        timeout=_REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    body = response.json()
    content: str = body["choices"][0]["message"]["content"]

    return _parse_llm_response(content, segments)


def _render_transcript_for_prompt(segments: list[dict[str, Any]]) -> str:
    lines = []
    for seg in segments:
        start = seg.get("start", 0.0)
        end = seg.get("end", 0.0)
        text = seg.get("text", "").strip()
        if text:
            lines.append(f"[{start:.1f}-{end:.1f}] {text}")
    return "\n".join(lines)


def _build_prompt(transcript_text: str) -> str:
    return (
        "Below is a timestamped transcript of a long-form video. Identify 5 to 8 "
        "self-contained, highlight-worthy moments that would work well as "
        "standalone short-form clips (15-60 seconds each). Each highlight must "
        "start and end at sensible sentence/thought boundaries from the given "
        "timestamps, and should be able to stand alone without missing context.\n\n"
        "Return STRICT JSON only, with this exact shape and no other text:\n"
        "{\n"
        '  "highlights": [\n'
        '    {"start_time": <float seconds>, "end_time": <float seconds>, '
        '"title": "<punchy short title>", "score": <float 0-1>}\n'
        "  ]\n"
        "}\n\n"
        f"Transcript:\n{transcript_text}"
    )


def _parse_llm_response(
    content: str, segments: list[dict[str, Any]]
) -> list[HighlightCandidate]:
    """Defensively parse the LLM's JSON response into validated candidates."""

    payload = _extract_json_object(content)
    raw_highlights = payload.get("highlights")
    if not isinstance(raw_highlights, list):
        raise ValueError("LLM response missing 'highlights' array")

    transcript_start = min((s.get("start", 0.0) for s in segments), default=0.0)
    transcript_end = max((s.get("end", 0.0) for s in segments), default=0.0)

    candidates: list[HighlightCandidate] = []
    for item in raw_highlights:
        if not isinstance(item, dict):
            continue
        try:
            start_time = float(item["start_time"])
            end_time = float(item["end_time"])
            title = str(item.get("title") or "Untitled highlight").strip()[:500]
            score = float(item.get("score", 0.5))
        except (KeyError, TypeError, ValueError):
            continue

        if end_time <= start_time:
            continue
        # Clamp to the transcript's actual bounds defensively.
        start_time = max(start_time, transcript_start)
        end_time = min(end_time, transcript_end)
        duration = end_time - start_time
        if duration < _MIN_CLIP_SECONDS or duration > (_MAX_CLIP_SECONDS * 2):
            # Wildly out-of-spec durations are dropped rather than silently
            # kept; a slightly-over-60s clip is still allowed through since
            # editors may trim it later, but anything absurd is discarded.
            continue

        score = min(max(score, 0.0), 1.0)
        candidates.append(
            HighlightCandidate(
                start_time=start_time, end_time=end_time, title=title, score=score
            )
        )

    if not candidates:
        raise ValueError("No valid highlight candidates parsed from LLM response")

    return candidates


def _extract_json_object(content: str) -> dict[str, Any]:
    """Extract a JSON object from LLM output, tolerating markdown fences/prose."""

    text = content.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("Could not locate a JSON object in LLM response")
    return json.loads(match.group(0))


def _heuristic_highlights(segments: list[dict[str, Any]]) -> list[HighlightCandidate]:
    """Fallback highlight selection: evenly spaced fixed-length windows.

    Used when the LLM call is unavailable or its output can't be trusted.
    Titles are derived from the leading transcript text in each window.
    """

    transcript_start = min((s.get("start", 0.0) for s in segments), default=0.0)
    transcript_end = max((s.get("end", 0.0) for s in segments), default=0.0)
    total_duration = transcript_end - transcript_start

    if total_duration <= 0:
        return []

    window = _FALLBACK_WINDOW_SECONDS
    num_windows = max(1, min(8, int(total_duration // window)))

    candidates: list[HighlightCandidate] = []
    for i in range(num_windows):
        start_time = transcript_start + i * window
        end_time = min(start_time + window, transcript_end)
        if end_time - start_time < _MIN_CLIP_SECONDS:
            continue

        title = _title_from_window(segments, start_time, end_time)
        candidates.append(
            HighlightCandidate(
                start_time=start_time,
                end_time=end_time,
                title=title,
                score=0.5,
            )
        )

    return candidates


def _title_from_window(
    segments: list[dict[str, Any]], start_time: float, end_time: float
) -> str:
    for seg in segments:
        seg_start = seg.get("start", 0.0)
        if start_time <= seg_start < end_time:
            text = str(seg.get("text", "")).strip()
            if text:
                return (text[:80] + "...") if len(text) > 80 else text
    return f"Highlight at {int(start_time)}s"
