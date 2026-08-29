"""Transcript model."""

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.video_job import VideoJob


class Transcript(Base):
    """Full transcription (with timestamped segments) of a VideoJob's source video."""

    __tablename__ = "transcripts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    video_job_id: Mapped[int] = mapped_column(
        ForeignKey("video_jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # list of {"start": float, "end": float, "text": str}
    segments: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    full_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    video_job: Mapped["VideoJob"] = relationship("VideoJob", back_populates="transcript")
