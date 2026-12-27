from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from backend.app.core.deps import enforce_company_access, get_current_user, parse_uuid, require_roles
from backend.app.core.security import hash_password
from backend.app.database import get_db
from backend.app.db_models.company import Company
from backend.app.db_models.user import User
from backend.app.schemas.auth import UserCreateRequest, UserOut, UserUpdateRequest

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=list[UserOut])
def list_users(
    company_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    query = db.query(User).options(joinedload(User.company))
    if current_user.role == "platform_super_admin":
        if company_id is not None:
            query = query.filter(User.company_id == company_id)
    else:
        query = query.filter(User.company_id == current_user.company_id)

    users = query.order_by(User.created_at.desc()).all()
    return [UserOut.model_validate(u) for u in users]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(User.email == normalized_email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    if current_user.role == "company_admin":
        if payload.role == "platform_super_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Company admins cannot create platform super admins",
            )
        if payload.company_id is not None and payload.company_id != current_user.company_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot create users in another company",
            )
        target_company_id = current_user.company_id
    else:
        if payload.role == "platform_super_admin":
            target_company_id = None
        else:
            if payload.company_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="company_id is required for non-super-admin users",
                )
            target_company = db.query(Company).filter(Company.id == payload.company_id).first()
            if not target_company:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target company not found")
            target_company_id = target_company.id

    user = User(
        company_id=target_company_id,
        name=payload.name.strip(),
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    user = db.query(User).options(joinedload(User.company)).filter(User.id == user.id).one()
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_roles("platform_super_admin", "company_admin")),
    db: Session = Depends(get_db),
) -> UserOut:
    parsed_id = parse_uuid(user_id, "user_id")
    user = db.query(User).options(joinedload(User.company)).filter(User.id == parsed_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if current_user.role != "platform_super_admin":
        enforce_company_access(current_user, user.company_id)
        if payload.role == "platform_super_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot assign platform_super_admin role",
            )

    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.role is not None:
        if payload.role == "platform_super_admin" and user.company_id is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="platform_super_admin must not be bound to a company",
            )
        if payload.role != "platform_super_admin" and user.company_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Company-scoped roles require a company_id",
            )
        user.role = payload.role
    if payload.is_active is not None:
        if user.id == current_user.id and not payload.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own account")
        user.is_active = payload.is_active

    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
