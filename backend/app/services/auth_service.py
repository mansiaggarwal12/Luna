"""
LUNA Authentication Service
===========================
Business logic for user account registration, password verification,
bearer access token issuance, refresh token rotation/revocation,
account deletion cascade, and personal health data export.
"""

from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.models.user import User
from backend.app.db.models.cycle import Cycle
from backend.app.db.models.prediction import Prediction
from backend.app.db.models.refresh_token import RefreshToken
from backend.app.db.models.base import utc_now
from backend.app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    TokenResponse,
    DataExportResponse,
    MessageResponse,
)
from backend.app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_token,
)


def set_refresh_cookie(response: Response, raw_token: str) -> None:
    """Helper to attach the HttpOnly secure refresh token cookie."""
    max_age_seconds = settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 3600
    response.set_cookie(
        key="luna_refresh_token",
        value=raw_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age_seconds,
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    """Helper to clear the refresh token cookie upon logout or invalidation."""
    response.delete_cookie(
        key="luna_refresh_token",
        path="/api/v1/auth",
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
    )


def register_user(db: Session, request: RegisterRequest) -> User:
    """
    Register a new user account.

    Args:
        db: Active SQLAlchemy database session.
        request: Validated RegisterRequest payload.

    Returns:
        Persisted User ORM instance.

    Raises:
        HTTPException 409: If email is already in use.
    """
    email = request.email.strip().lower()

    stmt = select(User).where(User.email == email)
    existing_user = db.scalars(stmt).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    pw_hash = hash_password(request.password)
    user = User(email=email, password_hash=pw_hash)

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    request: LoginRequest,
    response: Optional[Response] = None,
) -> TokenResponse:
    """
    Authenticate user credentials, issue signed JWT access token, and set HttpOnly refresh cookie.
    Uses generic authentication error message to prevent user enumeration.

    Args:
        db: Active SQLAlchemy database session.
        request: Validated LoginRequest payload.
        response: Optional FastAPI response for setting the HttpOnly cookie.

    Returns:
        TokenResponse containing bearer access token.

    Raises:
        HTTPException 401: If email does not exist or password does not match.
    """
    email = request.email.strip().lower()

    stmt = select(User).where(User.email == email)
    user = db.scalars(stmt).first()

    generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if user is None or not user.password_hash:
        raise generic_error

    if not verify_password(request.password, user.password_hash):
        raise generic_error

    # Issue access token
    access_token = create_access_token(user_id=user.id)

    # Issue persistent refresh token
    raw_refresh = generate_refresh_token()
    token_h = hash_token(raw_refresh)
    expires = utc_now() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    refresh_entity = RefreshToken(
        user_id=user.id,
        token_hash=token_h,
        expires_at=expires,
        revoked=False,
    )
    db.add(refresh_entity)
    db.commit()

    if response is not None:
        set_refresh_cookie(response, raw_refresh)

    return TokenResponse(access_token=access_token, token_type="bearer")


def rotate_refresh_token(
    db: Session,
    raw_token: Optional[str],
    response: Response,
) -> TokenResponse:
    """
    Validate the existing refresh token, revoke it, issue a rotated new refresh token,
    and return a fresh JWT access token.

    Args:
        db: Database session.
        raw_token: Plaintext token extracted from HttpOnly cookie or header.
        response: FastAPI response for updating the cookie.

    Returns:
        TokenResponse with fresh access token.

    Raises:
        HTTPException 401: If refresh token is missing, revoked, invalid, or expired.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token. Please log in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not raw_token:
        clear_refresh_cookie(response)
        raise unauthorized

    token_h = hash_token(raw_token)
    stmt = (
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_h)
        .with_for_update()
    )
    token_record = db.scalars(stmt).first()

    now = utc_now()
    if token_record is None or token_record.revoked or token_record.expires_at <= now:
        clear_refresh_cookie(response)
        # If token was already revoked, potential token reuse detected: revoke all user sessions
        if token_record and token_record.revoked:
            stmt_all = select(RefreshToken).where(
                RefreshToken.user_id == token_record.user_id,
                RefreshToken.revoked == False,
            )
            for active_tok in db.scalars(stmt_all).all():
                active_tok.revoked = True
            db.commit()
        raise unauthorized

    # Token rotation: invalidate current token
    token_record.revoked = True
    token_record.rotated_at = now

    # Issue new rotated refresh token
    new_raw_refresh = generate_refresh_token()
    new_token_h = hash_token(new_raw_refresh)
    new_expires = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    new_refresh_entity = RefreshToken(
        user_id=token_record.user_id,
        token_hash=new_token_h,
        expires_at=new_expires,
        revoked=False,
    )
    db.add(new_refresh_entity)
    db.commit()

    # Issue fresh access token
    new_access_token = create_access_token(user_id=token_record.user_id)
    set_refresh_cookie(response, new_raw_refresh)

    return TokenResponse(access_token=new_access_token, token_type="bearer")


def revoke_refresh_token(
    db: Session,
    raw_token: Optional[str],
    response: Response,
) -> MessageResponse:
    """
    Revoke the active refresh token in PostgreSQL and clear the client cookie.

    Args:
        db: Database session.
        raw_token: Plaintext token extracted from cookie.
        response: FastAPI response.

    Returns:
        MessageResponse confirming logout.
    """
    if raw_token:
        token_h = hash_token(raw_token)
        stmt = select(RefreshToken).where(RefreshToken.token_hash == token_h)
        token_record = db.scalars(stmt).first()
        if token_record is not None and not token_record.revoked:
            token_record.revoked = True
            token_record.rotated_at = utc_now()
            db.commit()

    clear_refresh_cookie(response)
    return MessageResponse(detail="Successfully logged out.")


def delete_user_account(
    db: Session,
    user: User,
    response: Response,
) -> MessageResponse:
    """
    Permanently delete the user account and all cascaded biological cycles,
    predictions, evaluation feedback, and active refresh sessions.

    Args:
        db: Active session.
        user: Authenticated User entity.
        response: FastAPI response to clear cookies.

    Returns:
        MessageResponse confirming deletion.
    """
    user_id = user.id
    db.delete(user)
    db.commit()

    clear_refresh_cookie(response)
    return MessageResponse(
        detail=f"User account {user_id} and all associated records permanently deleted."
    )


def export_user_data(db: Session, user: User) -> DataExportResponse:
    """
    Compile a complete, structured JSON export of all personal health records,
    chronological cycles, and model predictions belonging to the user.

    Args:
        db: Active session.
        user: Authenticated User entity.

    Returns:
        DataExportResponse containing all stored biological observations.
    """
    # Fetch all cycles ordered chronologically
    cycles_stmt = select(Cycle).where(Cycle.user_id == user.id).order_by(Cycle.cycle_number.asc())
    cycles = db.scalars(cycles_stmt).all()

    # Fetch all predictions ordered by timestamp
    preds_stmt = select(Prediction).where(Prediction.user_id == user.id).order_by(Prediction.prediction_timestamp.asc())
    predictions = db.scalars(preds_stmt).all()

    cycles_data = [
        {
            "id": str(c.id),
            "cycle_number": c.cycle_number,
            "cycle_length": c.cycle_length,
            "ovulation_day": c.ovulation_day,
            "menses_length": c.menses_length,
            "start_date": c.start_date.isoformat() if c.start_date else None,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in cycles
    ]

    preds_data = [
        {
            "id": str(p.id),
            "prediction_timestamp": p.prediction_timestamp.isoformat() if p.prediction_timestamp else None,
            "cycle_point": p.cycle_point,
            "cycle_interval_80": [p.cycle_lower, p.cycle_upper],
            "ovulation_point": p.ovulation_point,
            "ovulation_interval_80": [p.ovulation_lower, p.ovulation_upper],
            "joint_cycle_interval": [p.joint_cycle_lower, p.joint_cycle_upper],
            "joint_ovulation_interval": [p.joint_ovulation_lower, p.joint_ovulation_upper],
            "model_version": p.model_version,
            "calibration_version": p.calibration_version,
            "feedbacks": [
                {
                    "id": str(f.id),
                    "actual_cycle_length": f.actual_cycle_length,
                    "actual_ovulation_day": f.actual_ovulation_day,
                    "cycle_length_error": f.cycle_length_error,
                    "ovulation_day_error": f.ovulation_day_error,
                    "feedback_timestamp": f.feedback_timestamp.isoformat() if f.feedback_timestamp else None,
                }
                for f in p.feedbacks
            ],
        }
        for p in predictions
    ]

    return DataExportResponse(
        user_id=user.id,
        email=user.email,
        account_created_at=user.created_at,
        export_timestamp=utc_now(),
        cycles_count=len(cycles_data),
        predictions_count=len(preds_data),
        cycles=cycles_data,
        predictions=preds_data,
    )
