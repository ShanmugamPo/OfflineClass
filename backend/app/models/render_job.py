"""RenderJob model."""

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.clip import Clip


class RenderJobStatus(enum.StrEnum):
    """Lifecycle status of a final short-form render (captions/B-roll/music)."""

    queued = "queued"
    rendering = "rendering"
    done = "done"
    failed = "failed"


class RenderJob(Base, TimestampMixin):
    """A render task producing the final styled short from a Clip."""

    __tablename__ = "render_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    clip_id: Mapped[int] = mapped_column(
        ForeignKey("clips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    style_preset: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[RenderJobStatus] = mapped_column(
        Enum(RenderJobStatus, name="render_job_status"),
        default=RenderJobStatus.queued,
        nullable=False,
        index=True,
    )
    output_file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    clip: Mapped["Clip"] = relationship("Clip", back_populates="render_jobs")
