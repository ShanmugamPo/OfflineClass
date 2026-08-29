"""Celery application instance.

All long-running work (video download, transcription, clip detection,
rendering) must be dispatched as a Celery task rather than executed inline
in a FastAPI request handler.
"""

from celery import Celery

from app.config import settings

celery_app = Celery(
    "tharunam",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.video_tasks",
        "app.workers.clip_tasks",
        "app.workers.render_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    result_expires=3600,
)
