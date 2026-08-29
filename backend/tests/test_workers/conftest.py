"""Fixtures for worker task tests.

Celery tasks open their own DB session via `SessionLocal()` rather than
FastAPI's `get_db` dependency, so the `client`/`db_session` fixtures from the
top-level conftest don't apply here. Instead we point each worker module's
`SessionLocal` at a private in-memory SQLite engine for the duration of the
test.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models.base import Base


@pytest.fixture()
def task_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def task_session_local(task_engine):
    return sessionmaker(autocommit=False, autoflush=False, bind=task_engine)


@pytest.fixture()
def task_db(task_session_local):
    """A session for test setup/assertions, sharing the same StaticPool connection."""

    session = task_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def patch_video_tasks_session(monkeypatch, task_session_local):
    monkeypatch.setattr("app.workers.video_tasks.SessionLocal", task_session_local)


@pytest.fixture()
def patch_clip_tasks_session(monkeypatch, task_session_local):
    monkeypatch.setattr("app.workers.clip_tasks.SessionLocal", task_session_local)


@pytest.fixture()
def patch_render_tasks_session(monkeypatch, task_session_local):
    monkeypatch.setattr("app.workers.render_tasks.SessionLocal", task_session_local)
