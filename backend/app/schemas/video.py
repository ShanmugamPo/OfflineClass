"""Pydantic schemas for video ingestion and transcript endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.video_job import VideoJobStatus


class VideoJobCreate(BaseModel):
    """Payload for submitting a new YouTube video for ingestion."""

    youtube_url: str = Field(min_length=1, max_length=2048)


class VideoJobResponse(BaseModel):
    """Public representation of a VideoJob."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    youtube_url: str
    title: str | None
    duration_seconds: int | None
    status: VideoJobStatus
    created_at: datetime
    updated_at: datetime


class TranscriptSegment(BaseModel):
    """A single timestamped transcript segment."""

    start: float
    end: float
    text: str


class TranscriptResponse(BaseModel):
    """Public representation of a Transcript."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    video_job_id: int
    language: str | None
    segments: list[dict[str, Any]]
    full_text: str
    created_at: datetime
