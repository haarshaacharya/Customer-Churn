from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.api.auth import slugify_company_name
from backend.app.core.deps import get_current_user, parse_uuid, require_roles
from backend.app.database import get_db
from backend.app.db_models.company import Company
from backend.app.db_models.user import User
from backend.app.schemas.auth import CompanyCreateRequest, CompanyOut, CompanyUpdateRequest

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("/me", response_model=CompanyOut | None)
def get_my_company(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CompanyOut | None:
    if current_user.company_id is None:
        return None
    company = db.query(Company).filter(Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    return CompanyOut.model_validate(company)


@router.patch("/me", response_model=CompanyOut)
def update_my_company(
    payload: CompanyUpdateRequest,
    current_user: User = Depends(require_roles("company_admin")),
    db: Session = Depends(get_db),
) -> CompanyOut:
    company = db.query(Company).filter(Company.id == current_user.company_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    if payload.name is not None:
        company.name = payload.name.strip()
    db.commit()
    db.refresh(company)
    return CompanyOut.model_validate(company)


@router.get("", response_model=list[CompanyOut])
def list_companies(
    current_user: User = Depends(require_roles("platform_super_admin")),
    db: Session = Depends(get_db),
) -> list[CompanyOut]:
    companies = db.query(Company).order_by(Company.created_at.desc()).all()
    return [CompanyOut.model_validate(c) for c in companies]


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateRequest,
    current_user: User = Depends(require_roles("platform_super_admin")),
    db: Session = Depends(get_db),
) -> CompanyOut:
    base_slug = slugify_company_name(payload.slug or payload.name)
    slug = base_slug
    if db.query(Company).filter(Company.slug == slug).first():
        slug = f"{base_slug[:160]}-{uuid.uuid4().hex[:8]}"

    company = Company(name=payload.name.strip(), slug=slug, is_active=True)
    db.add(company)
    db.commit()
    db.refresh(company)
    return CompanyOut.model_validate(company)


@router.patch("/{company_id}", response_model=CompanyOut)
def update_company(
    company_id: str,
    payload: CompanyUpdateRequest,
    current_user: User = Depends(require_roles("platform_super_admin")),
    db: Session = Depends(get_db),
) -> CompanyOut:
    parsed_id = parse_uuid(company_id, "company_id")
    company = db.query(Company).filter(Company.id == parsed_id).first()
    if not company:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company not found")
    if payload.name is not None:
        company.name = payload.name.strip()
    if payload.is_active is not None:
        company.is_active = payload.is_active
    db.commit()
    db.refresh(company)
    return CompanyOut.model_validate(company)
