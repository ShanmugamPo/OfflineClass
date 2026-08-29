"""Clip model."""

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.render_job import RenderJob
    from app.models.video_job import VideoJob


class ClipStatus(enum.StrEnum):
    """Lifecycle status of a candidate short-form clip."""

    pending = "pending"
    rendering = "rendering"
    ready = "ready"
    failed = "failed"


class Clip(Base, TimestampMixin):
    """A candidate short-form clip cut from a VideoJob's source video."""

    __tablename__ = "clips"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    video_job_id: Mapped[int] = mapped_column(
        ForeignKey("video_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[ClipStatus] = mapped_column(
        Enum(ClipStatus, name="clip_status"),
        default=ClipStatus.pending,
        nullable=False,
        index=True,
    )
    rendered_file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    video_job: Mapped["VideoJob"] = relationship("VideoJob", back_populates="clips")
    render_jobs: Mapped[list["RenderJob"]] = relationship(
        "RenderJob", back_populates="clip", cascade="all, delete-orphan"
    )
