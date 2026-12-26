from __future__ import annotations

import uuid
from typing import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.security import decode_token
from backend.app.database import get_db
from backend.app.db_models.company import Company
from backend.app.db_models.user import User

ALL_ROLES = (
    "platform_super_admin",
    "company_admin",
    "data_analyst",
    "retention_manager",
    "executive",
)

bearer_scheme = HTTPBearer(auto_error=False)


def parse_uuid(value: str | uuid.UUID, field_name: str = "id") -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid UUID for {field_name}",
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = parse_uuid(payload.get("sub", ""), "sub")
    except (jwt.PyJWTError, HTTPException):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.role != "platform_super_admin":
        if user.company_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not assigned to an active company",
            )
        company = db.query(Company).filter(Company.id == user.company_id).first()
        if not company or not company.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Company workspace is inactive",
            )

    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return _checker


def enforce_company_access(current_user: User, resource_company_id: uuid.UUID | None) -> None:
    """Ensure company-scoped users can never access another company's resources."""
    if current_user.role == "platform_super_admin":
        return
    if resource_company_id is None or current_user.company_id != resource_company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this company workspace",
        )


def resolve_target_company_id(
    current_user: User,
    requested_company_id: uuid.UUID | None = None,
) -> uuid.UUID:
    """Never trust frontend-supplied company_id without validating authorization."""
    if current_user.role == "platform_super_admin":
        if requested_company_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="platform_super_admin must specify a target company_id",
            )
        return requested_company_id

    if requested_company_id is not None and requested_company_id != current_user.company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot act on behalf of another company",
        )
    assert current_user.company_id is not None
    return current_user.company_id
