"""Authentication endpoints: register, login, refresh, logout, and profile."""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.auth import (
    RefreshRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdate,
)
from app.services import auth_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    """Register a new user.

    NOTE: consider rate-limiting this endpoint (e.g. per-IP) at the gateway/
    middleware layer to mitigate account-enumeration and spam signups.
    """

    return auth_service.register_user(
        db, email=payload.email, password=payload.password, full_name=payload.full_name
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate with email/password and return an access/refresh token pair.

    NOTE: consider rate-limiting this endpoint (e.g. per-IP and per-email) at
    the gateway/middleware layer to mitigate brute-force credential attacks.
    """

    access_token, refresh_token = auth_service.authenticate_user(
        db, email=payload.email, password=payload.password
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Exchange a valid refresh token for a new access/refresh token pair."""

    access_token, refresh_token = auth_service.refresh_access_token(
        db, refresh_token=payload.refresh_token
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshRequest, db: Session = Depends(get_db)) -> None:
    """Revoke a refresh token, effectively logging the user out of that session."""

    auth_service.revoke_refresh_token(db, refresh_token=payload.refresh_token)


@router.get("/me", response_model=UserResponse)
async def read_current_user(user: User = Depends(get_current_user)) -> User:
    """Return the currently authenticated user's profile."""

    return user


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    payload: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Update the currently authenticated user's full name."""

    if payload.full_name is not None:
        user.full_name = payload.full_name
        db.add(user)
        db.commit()
        db.refresh(user)
    return user
