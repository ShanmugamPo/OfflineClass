"""Shared FastAPI dependencies (DB session, current-user resolution)."""

import logging

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User

logger = logging.getLogger(__name__)

# Token endpoint path is provided by the auth router (mounted later at
# /api/v1/auth/login). Declared here so Swagger's "Authorize" flow works
# even before that router is wired up.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def decode_access_token(token: str) -> dict | None:
    """Decode and validate a JWT access token, returning its payload or None."""

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        logger.info("Failed to decode JWT token")
        return None

    if payload.get("type") != "access":
        return None
    return payload


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the currently authenticated user from a bearer access token.

    Raises 401 if the token is missing, invalid, expired, or does not map to
    an active user.
    """

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if token is None:
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None or not getattr(user, "is_active", True):
        raise credentials_exception

    return user
