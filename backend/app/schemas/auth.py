"""
LUNA Authentication Pydantic Schemas
====================================
Request and response models for user registration, authentication, token issuance,
and authenticated identity representation.
"""

import uuid
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    """Payload for user account creation."""
    email: str = Field(
        ...,
        description="User email address.",
        examples=["user@example.com"],
    )
    password: str = Field(
        ...,
        min_length=8,
        description="Account password (minimum 8 characters).",
        examples=["superSecretPassword123"],
    )

    @field_validator("email")
    @classmethod
    def validate_and_normalize_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1] or len(v) < 5:
            raise ValueError("A valid email address is required.")
        return v


class LoginRequest(BaseModel):
    """Payload for user credential authentication."""
    email: str = Field(
        ...,
        description="User email address.",
        examples=["user@example.com"],
    )
    password: str = Field(
        ...,
        description="Account password.",
        examples=["superSecretPassword123"],
    )

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class TokenResponse(BaseModel):
    """Bearer access token response."""
    access_token: str = Field(..., description="Signed HS256 JWT access token.")
    token_type: str = Field("bearer", description="Token scheme type.")


class UserResponse(BaseModel):
    """Public user identity model (never exposes password hash or secrets)."""
    id: uuid.UUID = Field(..., description="Unique user identifier.")
    email: Optional[str] = Field(None, description="User email address.")
    created_at: datetime = Field(..., description="UTC account registration timestamp.")

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    """Generic status or confirmation message response."""
    detail: str = Field(..., description="Status explanation message.")


class DataExportResponse(BaseModel):
    """Complete GDPR-aligned personal health and prediction data export payload."""
    user_id: uuid.UUID
    email: Optional[str]
    account_created_at: datetime
    export_timestamp: datetime
    cycles_count: int
    predictions_count: int
    cycles: List[Dict[str, Any]]
    predictions: List[Dict[str, Any]]
