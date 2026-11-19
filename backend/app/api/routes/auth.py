"""
LUNA Authentication Routes
==========================
Endpoints for user registration, credential login, token refresh rotation,
session revocation (logout), personal data export, and account deletion.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Request, Response, Cookie, status
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.core.limiter import limiter
from backend.app.db.database import get_db
from backend.app.db.models.user import User
from backend.app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    UserResponse,
    MessageResponse,
    DataExportResponse,
)
from backend.app.services.auth_service import (
    register_user,
    authenticate_user,
    rotate_refresh_token,
    revoke_refresh_token,
    delete_user_account,
    export_user_data,
)
from backend.app.api.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register new user account",
)
@limiter.limit(settings.RATE_LIMIT_REGISTER)
def register(
    request: Request,
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    """
    Create a new user account with hashed password credentials.
    Rejects duplicate emails with HTTP 409.
    Rate-limited to prevent automated spam account generation.
    Never returns password hash or sensitive internals.
    """
    user = register_user(db=db, request=payload)
    return UserResponse(
        id=user.id,
        email=user.email,
        created_at=user.created_at,
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate credentials and obtain access token",
)
@limiter.limit(settings.RATE_LIMIT_LOGIN)
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Verify email and password credentials and return a signed HS256 JWT access token.
    Sets an HttpOnly, secure refresh token cookie for session persistence.
    Rate-limited to protect against brute-force attacks.
    """
    return authenticate_user(db=db, request=payload, response=response)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token and issue fresh access token",
)
def refresh(
    response: Response,
    luna_refresh_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Exchange an existing valid HttpOnly refresh token for a newly rotated refresh token
    and a fresh JWT access token.
    Invalidates the old refresh token to prevent replay attacks.
    """
    return rotate_refresh_token(
        db=db,
        raw_token=luna_refresh_token,
        response=response,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke active session and clear refresh cookie",
)
def logout(
    response: Response,
    luna_refresh_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Revoke the active refresh token in PostgreSQL and instruct the browser
    to delete the HttpOnly session cookie.
    """
    return revoke_refresh_token(
        db=db,
        raw_token=luna_refresh_token,
        response=response,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile",
)
def get_me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """
    Return the public profile of the currently authenticated user identified by JWT.
    """
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        created_at=current_user.created_at,
    )


@router.get(
    "/export",
    response_model=DataExportResponse,
    status_code=status.HTTP_200_OK,
    summary="Export all user cycle and prediction data",
)
def export_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DataExportResponse:
    """
    Export all historical cycles, prediction intervals, and feedback outcomes
    belonging to the authenticated user in standard JSON format.
    """
    return export_user_data(db=db, user=current_user)


@router.delete(
    "/me",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Permanently delete user account and all personal data",
)
def delete_me(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """
    Permanently delete the authenticated user account and execute a cascading
    wipe of all completed cycles, predictions, feedbacks, and refresh tokens.
    """
    return delete_user_account(db=db, user=current_user, response=response)
