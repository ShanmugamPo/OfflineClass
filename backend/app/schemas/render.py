"""Pydantic schemas for render job endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.render_job import RenderJobStatus


class RenderJobCreate(BaseModel):
    """Payload for requesting a rendered short from a Clip."""

    style_preset: str | None = Field(default=None, max_length=100)


class RenderJobResponse(BaseModel):
    """Public representation of a RenderJob."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    clip_id: int
    style_preset: str | None
    status: RenderJobStatus
    output_file_path: str | None
    created_at: datetime
    updated_at: datetime
