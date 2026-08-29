"""Business logic for user registration, authentication, and token lifecycle."""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.exceptions import ConflictError, UnauthorizedError
from app.models import RefreshToken, User

logger = logging.getLogger(__name__)


def get_user_by_email(db: Session, email: str) -> User | None:
    """Look up a user by email address."""

    return db.query(User).filter(User.email == email).first()


def register_user(db: Session, email: str, password: str, full_name: str | None) -> User:
    """Create a new user with a bcrypt-hashed password.

    Raises ConflictError if the email is already registered.
    """

    if get_user_by_email(db, email) is not None:
        raise ConflictError("A user with this email already exists")

    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Registered new user id=%s", user.id)
    return user


def _issue_tokens(db: Session, user: User) -> tuple[str, str]:
    """Create and persist a new access/refresh token pair for a user."""

    access_token = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    expires_at = datetime.now(UTC) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    db.add(
        RefreshToken(
            user_id=user.id,
            token=refresh_token,
            expires_at=expires_at,
            revoked=False,
        )
    )
    db.commit()
    return access_token, refresh_token


def authenticate_user(db: Session, email: str, password: str) -> tuple[str, str]:
    """Validate credentials and issue a new access/refresh token pair.

    Raises UnauthorizedError on invalid credentials or inactive account.
    """

    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        raise UnauthorizedError("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive")

    return _issue_tokens(db, user)


def refresh_access_token(db: Session, refresh_token: str) -> tuple[str, str]:
    """Exchange a valid, unrevoked refresh token for a new token pair (rotation).

    The presented refresh token is revoked and replaced by a newly issued one.
    Raises UnauthorizedError if the token is invalid, expired, revoked, or
    unknown to the database.
    """

    payload = decode_token(refresh_token)
    if payload is None or payload.get("type") != "refresh":
        raise UnauthorizedError("Invalid refresh token")

    stored = db.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    if stored is None or stored.revoked:
        raise UnauthorizedError("Refresh token has been revoked or does not exist")

    expires_at = stored.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < datetime.now(UTC):
        raise UnauthorizedError("Refresh token has expired")

    user_id = payload.get("sub")
    user = db.query(User).filter(User.id == int(user_id)).first() if user_id else None
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")

    # Rotate: revoke the presented token, then issue a fresh pair.
    stored.revoked = True
    db.add(stored)
    db.commit()

    return _issue_tokens(db, user)


def revoke_refresh_token(db: Session, refresh_token: str) -> None:
    """Revoke a refresh token (logout). Silently no-ops if the token is unknown."""

    stored = db.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    if stored is None:
        logger.info("Attempted to revoke unknown refresh token")
        return

    stored.revoked = True
    db.add(stored)
    db.commit()
