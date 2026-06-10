from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Company, CompanyStatus, User
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import (
    DUMMY_HASH,
    clear_session_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    set_session_cookie,
    verify_password,
)

router = APIRouter()

_INVALID_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid email or password.",
)

_EMAIL_TAKEN = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="An account with this email already exists.",
)


@router.post(
    "/api/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
)
def register(
    body: RegisterIn, response: Response, db: Session = Depends(get_db)
) -> TokenOut:
    if db.scalar(select(User).where(User.email == body.email)) is not None:
        raise _EMAIL_TAKEN

    company = db.scalar(select(Company).where(Company.name == body.company))
    if company is None:
        company = Company(name=body.company, status=CompanyStatus.active)
        db.add(company)

    user = User(
        name=body.name,
        email=body.email,
        password_hash=hash_password(body.password),
        role=body.role,
        company=company,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _EMAIL_TAKEN

    db.refresh(user)
    token = create_access_token(str(user.id))
    set_session_cookie(response, token)
    return TokenOut(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.post("/api/login", response_model=TokenOut)
def login(
    body: LoginIn, response: Response, db: Session = Depends(get_db)
) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email))

    if user is None:
        verify_password(body.password, DUMMY_HASH)
        raise _INVALID_CREDENTIALS

    if not verify_password(body.password, user.password_hash):
        raise _INVALID_CREDENTIALS

    if not user.is_active:
        raise _INVALID_CREDENTIALS

    if user.company.status != CompanyStatus.active:
        raise _INVALID_CREDENTIALS

    token = create_access_token(str(user.id))
    set_session_cookie(response, token)
    return TokenOut(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


@router.post("/api/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    clear_session_cookie(response)


@router.get("/api/auth/verify", status_code=status.HTTP_204_NO_CONTENT)
def verify(current_user: User = Depends(get_current_user)) -> None:
    return None


@router.get("/api/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)
