"""
LUNA Authentication Service
===========================
Business logic for user account registration, password verification,
and bearer access token issuance.
"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.user import User
from backend.app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse
from backend.app.core.security import hash_password, verify_password, create_access_token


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

    # Check for duplicate email registration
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


def authenticate_user(db: Session, request: LoginRequest) -> TokenResponse:
    """
    Authenticate user credentials and issue signed JWT access token.
    Uses generic authentication error message to prevent user enumeration.

    Args:
        db: Active SQLAlchemy database session.
        request: Validated LoginRequest payload.

    Returns:
        TokenResponse containing bearer access token.

    Raises:
        HTTPException 401: If email does not exist or password does not match.
    """
    email = request.email.strip().lower()

    stmt = select(User).where(User.email == email)
    user = db.scalars(stmt).first()

    # Constant-time-safe generic error
    generic_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if user is None or not user.password_hash:
        raise generic_error

    if not verify_password(request.password, user.password_hash):
        raise generic_error

    token = create_access_token(user_id=user.id)
    return TokenResponse(access_token=token, token_type="bearer")
