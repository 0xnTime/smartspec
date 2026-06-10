from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import CompanyUserOut
from app.security import get_current_user

router = APIRouter(prefix="/api/company", tags=["company"])


@router.get("/users", response_model=list[CompanyUserOut])
def list_company_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[User]:
    users = db.scalars(
        select(User)
        .where(User.company_id == current_user.company_id)
        .order_by(User.name)
    ).all()
    return list(users)
