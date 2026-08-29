"""VideoJob model."""

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.clip import Clip
    from app.models.transcript import Transcript
    from app.models.user import User


class VideoJobStatus(enum.StrEnum):
    """Lifecycle status of a video ingestion job."""

    queued = "queued"
    downloading = "downloading"
    downloaded = "downloaded"
    failed = "failed"


class VideoJob(Base, TimestampMixin):
    """A user-submitted YouTube video pending/being processed by the pipeline."""

    __tablename__ = "video_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    youtube_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[VideoJobStatus] = mapped_column(
        Enum(VideoJobStatus, name="video_job_status"),
        default=VideoJobStatus.queued,
        nullable=False,
        index=True,
    )
    source_file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="video_jobs")
    transcript: Mapped["Transcript | None"] = relationship(
        "Transcript", back_populates="video_job", cascade="all, delete-orphan", uselist=False
    )
    clips: Mapped[list["Clip"]] = relationship(
        "Clip", back_populates="video_job", cascade="all, delete-orphan"
    )
