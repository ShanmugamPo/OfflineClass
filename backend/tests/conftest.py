"""Shared pytest fixtures for the Tharunam backend test suite.

Sets required environment variables *before* importing any `app.*` module
(pydantic-settings validates `DATABASE_URL`/`SECRET_KEY` as required fields
at import time), then wires a SQLite in-memory database into FastAPI's
`get_db` dependency so tests never touch a real Postgres/Redis/S3/etc.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DODO_WEBHOOK_SECRET", "test-dodo-webhook-secret")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.auth.jwt import create_access_token, hash_password  # noqa: E402
from app.database import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.models.base import Base  # noqa: E402


@pytest.fixture()
def db_engine():
    """A fresh SQLite in-memory engine per test.

    `StaticPool` keeps a single underlying connection alive for the engine's
    lifetime so the in-memory database persists across the multiple
    connections SQLAlchemy/FastAPI open during a test.
    """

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
def db_session(db_engine):
    """A SQLAlchemy session bound to the per-test in-memory engine."""

    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    """A FastAPI TestClient with `get_db` overridden to the test session."""

    def _get_db_override():
        yield db_session

    app.dependency_overrides[get_db] = _get_db_override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def test_user(db_session) -> User:
    """A persisted user with a known password, for authenticated requests."""

    user = User(
        email="test@example.com",
        hashed_password=hash_password("password123"),
        full_name="Test User",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def other_user(db_session) -> User:
    """A second persisted user, used to exercise ownership checks."""

    user = User(
        email="other@example.com",
        hashed_password=hash_password("password123"),
        full_name="Other User",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def auth_headers(test_user: User) -> dict[str, str]:
    """Authorization header carrying a valid access token for `test_user`."""

    token = create_access_token({"sub": str(test_user.id)})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def other_auth_headers(other_user: User) -> dict[str, str]:
    """Authorization header carrying a valid access token for `other_user`."""

    token = create_access_token({"sub": str(other_user.id)})
    return {"Authorization": f"Bearer {token}"}
