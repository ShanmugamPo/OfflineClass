"""Initial schema: users, refresh_tokens, video_jobs, transcripts, clips,
render_jobs, subscriptions.

Hand-written because no local PostgreSQL instance was reachable to run
`alembic revision --autogenerate` against (connection to localhost:5432
was refused). This migration mirrors the models in app/models/ exactly;
regenerate/diff with autogenerate once a real database is available to
confirm parity.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    # --- users ---------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # --- refresh_tokens --------------------------------------------------
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_refresh_tokens_id", "refresh_tokens", ["id"])
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_token", "refresh_tokens", ["token"], unique=True)

    # --- video_jobs ------------------------------------------------------
    video_job_status = sa.Enum(
        "queued", "downloading", "downloaded", "failed", name="video_job_status"
    )
    op.create_table(
        "video_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("youtube_url", sa.String(length=2048), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            video_job_status,
            nullable=False,
            server_default="queued",
        ),
        sa.Column("source_file_path", sa.String(length=1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_video_jobs_id", "video_jobs", ["id"])
    op.create_index("ix_video_jobs_user_id", "video_jobs", ["user_id"])
    op.create_index("ix_video_jobs_status", "video_jobs", ["status"])

    # --- transcripts (1:1 with video_jobs) --------------------------------
    op.create_table(
        "transcripts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "video_job_id",
            sa.Integer(),
            sa.ForeignKey("video_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("language", sa.String(length=16), nullable=True),
        sa.Column("segments", sa.JSON(), nullable=False),
        sa.Column("full_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_transcripts_id", "transcripts", ["id"])
    op.create_index(
        "ix_transcripts_video_job_id", "transcripts", ["video_job_id"], unique=True
    )

    # --- clips -------------------------------------------------------------
    clip_status = sa.Enum(
        "pending", "rendering", "ready", "failed", name="clip_status"
    )
    op.create_table(
        "clips",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "video_job_id",
            sa.Integer(),
            sa.ForeignKey("video_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("start_time", sa.Float(), nullable=False),
        sa.Column("end_time", sa.Float(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column(
            "status",
            clip_status,
            nullable=False,
            server_default="pending",
        ),
        sa.Column("rendered_file_path", sa.String(length=1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_clips_id", "clips", ["id"])
    op.create_index("ix_clips_video_job_id", "clips", ["video_job_id"])
    op.create_index("ix_clips_status", "clips", ["status"])

    # --- render_jobs ---------------------------------------------------------
    render_job_status = sa.Enum(
        "queued", "rendering", "done", "failed", name="render_job_status"
    )
    op.create_table(
        "render_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "clip_id",
            sa.Integer(),
            sa.ForeignKey("clips.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("style_preset", sa.String(length=100), nullable=True),
        sa.Column(
            "status",
            render_job_status,
            nullable=False,
            server_default="queued",
        ),
        sa.Column("output_file_path", sa.String(length=1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_render_jobs_id", "render_jobs", ["id"])
    op.create_index("ix_render_jobs_clip_id", "render_jobs", ["clip_id"])
    op.create_index("ix_render_jobs_status", "render_jobs", ["status"])

    # --- subscriptions ---------------------------------------------------------
    subscription_status = sa.Enum(
        "active", "canceled", "past_due", name="subscription_status"
    )
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("plan", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            subscription_status,
            nullable=False,
            server_default="active",
        ),
        sa.Column(
            "credits_remaining", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("renews_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_subscriptions_id", "subscriptions", ["id"])
    op.create_index("ix_subscriptions_user_id", "subscriptions", ["user_id"])
    op.create_index("ix_subscriptions_status", "subscriptions", ["status"])


def downgrade() -> None:
    op.drop_index("ix_subscriptions_status", table_name="subscriptions")
    op.drop_index("ix_subscriptions_user_id", table_name="subscriptions")
    op.drop_index("ix_subscriptions_id", table_name="subscriptions")
    op.drop_table("subscriptions")
    sa.Enum(name="subscription_status").drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_render_jobs_status", table_name="render_jobs")
    op.drop_index("ix_render_jobs_clip_id", table_name="render_jobs")
    op.drop_index("ix_render_jobs_id", table_name="render_jobs")
    op.drop_table("render_jobs")
    sa.Enum(name="render_job_status").drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_clips_status", table_name="clips")
    op.drop_index("ix_clips_video_job_id", table_name="clips")
    op.drop_index("ix_clips_id", table_name="clips")
    op.drop_table("clips")
    sa.Enum(name="clip_status").drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_transcripts_video_job_id", table_name="transcripts")
    op.drop_index("ix_transcripts_id", table_name="transcripts")
    op.drop_table("transcripts")

    op.drop_index("ix_video_jobs_status", table_name="video_jobs")
    op.drop_index("ix_video_jobs_user_id", table_name="video_jobs")
    op.drop_index("ix_video_jobs_id", table_name="video_jobs")
    op.drop_table("video_jobs")
    sa.Enum(name="video_job_status").drop(op.get_bind(), checkfirst=True)

    op.drop_index("ix_refresh_tokens_token", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
