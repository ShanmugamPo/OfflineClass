"""Pydantic schemas for clip endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.clip import ClipStatus


class ClipResponse(BaseModel):
    """Public representation of a candidate short-form clip."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    video_job_id: int
    start_time: float
    end_time: float
    title: str | None
    score: float | None
    status: ClipStatus
    rendered_file_path: str | None
    created_at: datetime
    updated_at: datetime


class ClipUpdate(BaseModel):
    """Payload for adjusting a clip's in/out points.

    Adjusting either boundary resets the clip to `pending` so it gets
    re-rendered from the new range.
    """

    start_time: float | None = Field(default=None, ge=0)
    end_time: float | None = Field(default=None, ge=0)


class ClipGenerateResponse(BaseModel):
    """Response returned when clip generation has been enqueued."""

    video_job_id: int
    status: str = "queued"
    message: str = "Clip generation has been queued"
