"""Tests for the Celery task bodies in app.workers.*.

Every external dependency (yt-dlp, faster-whisper, ffmpeg, the LLM, S3) is
mocked - these tests exercise only the task's own control flow and DB state
transitions, invoked as plain functions (never through a real broker).
"""
