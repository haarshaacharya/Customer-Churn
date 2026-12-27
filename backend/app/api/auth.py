from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session, joinedload

from backend.app.core.deps import bearer_scheme, get_current_user, parse_uuid
from backend.app.core.logging_config import logger
from backend.app.core.security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    revoke_token,
    verify_password,
    verify_password_fingerprint,
)
from backend.app.database import get_db
from backend.app.db_models.company import Company
from backend.app.db_models.user import User
from backend.app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def slugify_company_name(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return base or "company"


def _issue_token_response(user: User) -> TokenResponse:
    company_id_str = str(user.company_id) if user.company_id else None
    access_token, expires_in = create_access_token(
        user_id=str(user.id),
        email=user.email,
        role=user.role,
        company_id=company_id_str,
    )
    refresh_token = create_refresh_token(
        user_id=str(user.id),
        role=user.role,
        company_id=company_id_str,
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_workspace(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    existing_user = db.query(User).filter(User.email == normalized_email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    base_slug = slugify_company_name(payload.company_name)
    slug = base_slug
    if db.query(Company).filter(Company.slug == slug).first():
        slug = f"{base_slug[:160]}-{uuid.uuid4().hex[:8]}"

    company = Company(name=payload.company_name.strip(), slug=slug, is_active=True)
    db.add(company)
    db.flush()

    user = User(
        company_id=company.id,
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="company_admin",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user = db.query(User).options(joinedload(User.company)).filter(User.id == user.id).one()

    logger.info("Registered company workspace", extra={"user_id": str(user.id), "company_id": str(company.id)})
    return _issue_token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    normalized_email = payload.email.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.company))
        .filter(User.email == normalized_email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    if user.role != "platform_super_admin":
        if not user.company or not user.company.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Company workspace is disabled",
            )

    logger.info("User logged in", extra={"user_id": str(user.id), "company_id": str(user.company_id)})
    return _issue_token_response(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = parse_uuid(decoded.get("sub", ""), "sub")
    except (jwt.PyJWTError, HTTPException):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user = (
        db.query(User)
        .options(joinedload(User.company))
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive")

    if user.role != "platform_super_admin" and (not user.company or not user.company.is_active):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Company workspace is inactive")

    exp_ts = decoded.get("exp")
    exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None
    revoke_token(str(decoded.get("jti", "")), exp_dt)

    return _issue_token_response(user)


@router.post("/logout")
def logout(
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    if credentials and credentials.credentials:
        try:
            decoded = decode_token(credentials.credentials, expected_type="access")
            exp_ts = decoded.get("exp")
            exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None
            revoke_token(str(decoded.get("jti", "")), exp_dt)
        except jwt.PyJWTError:
            pass

    if payload and payload.refresh_token:
        try:
            decoded_refresh = decode_token(payload.refresh_token, expected_type="refresh")
            exp_ts = decoded_refresh.get("exp")
            exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None
            revoke_token(str(decoded_refresh.get("jti", "")), exp_dt)
        except jwt.PyJWTError:
            pass

    logger.info("User logged out", extra={"user_id": str(current_user.id)})
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    user = (
        db.query(User)
        .options(joinedload(User.company))
        .filter(User.id == current_user.id)
        .one()
    )
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    user = db.query(User).options(joinedload(User.company)).filter(User.id == current_user.id).one()
    user.name = payload.name.strip()
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.query(User).filter(User.id == current_user.id).one()
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully"}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email, User.is_active.is_(True)).first()
    if user:
        # Token is generated internally without returning secrets in the response.
        _ = create_password_reset_token(
            user_id=str(user.id),
            email=user.email,
            password_hash=user.password_hash,
        )
        logger.info("Password reset requested", extra={"user_id": str(user.id)})
    return {
        "message": "If an active account exists for this email, a password reset token has been generated."
    }


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        decoded = decode_token(payload.token, expected_type="password_reset")
        user_id = parse_uuid(decoded.get("sub", ""), "sub")
    except (jwt.PyJWTError, HTTPException):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user or not verify_password_fingerprint(decoded, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is no longer valid",
        )

    user.password_hash = hash_password(payload.new_password)
    db.commit()

    exp_ts = decoded.get("exp")
    exp_dt = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None
    revoke_token(str(decoded.get("jti", "")), exp_dt)
    return {"message": "Password has been reset successfully"}
