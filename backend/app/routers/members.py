from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_membership, require_role
from app.models import ProjectMembership, User, UserRole
from app.schemas import MemberIn, MemberOut, MemberRoleIn
from app.security import get_current_user

router = APIRouter(
    prefix="/api/projects/{project_id}/members", tags=["members"]
)

_USER_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="User not found.",
)

_MEMBER_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Member not found.",
)


def _admin_count(db: Session, project_id: uuid.UUID) -> int:
    """Count admins in a project — the basis of the last-admin guard."""
    return db.scalar(
        select(func.count())
        .select_from(ProjectMembership)
        .where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.role == UserRole.admin,
        )
    )


@router.get("", response_model=list[MemberOut])
def list_members(
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> list[MemberOut]:
    """List a project's members (any member may read), each with their access role."""
    memberships = db.scalars(
        select(ProjectMembership)
        .where(ProjectMembership.project_id == membership.project_id)
        .order_by(ProjectMembership.created_at)
    ).all()
    return [
        MemberOut(user_id=m.user_id, name=m.user.name, email=m.user.email, role=m.role)
        for m in memberships
    ]


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    body: MemberIn,
    membership: ProjectMembership = Depends(require_role(UserRole.admin)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemberOut:
    """Add a company colleague to the project with a role (admin-only)."""
    project_id = membership.project_id

    target = db.scalar(
        select(User).where(
            User.id == body.user_id,
            User.company_id == current_user.company_id,
        )
    )
    if target is None:
        raise _USER_NOT_FOUND

    existing = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == target.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This user is already a member of the project.",
        )

    new_membership = ProjectMembership(
        project_id=project_id, user_id=target.id, role=body.role
    )
    db.add(new_membership)
    db.commit()
    return MemberOut(
        user_id=target.id, name=target.name, email=target.email, role=body.role
    )


@router.patch("/{user_id}", response_model=MemberOut)
def change_member_role(
    user_id: uuid.UUID,
    body: MemberRoleIn,
    membership: ProjectMembership = Depends(require_role(UserRole.admin)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemberOut:
    """Change a member's access role (admin-only), with the last-admin guard."""
    project_id = membership.project_id

    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another admin must change your role.",
        )

    target = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if target is None:
        raise _MEMBER_NOT_FOUND

    if (
        target.role == UserRole.admin
        and body.role != UserRole.admin
        and _admin_count(db, project_id) <= 1
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The project must keep at least one admin.",
        )

    target.role = body.role
    db.commit()
    return MemberOut(
        user_id=target.user_id,
        name=target.user.name,
        email=target.user.email,
        role=target.role,
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    user_id: uuid.UUID,
    membership: ProjectMembership = Depends(require_role(UserRole.admin)),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Remove a member from the project (admin-only), with the last-admin guard."""
    project_id = membership.project_id

    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another admin must remove you.",
        )

    target = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if target is None:
        raise _MEMBER_NOT_FOUND

    if target.role == UserRole.admin and _admin_count(db, project_id) <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The project must keep at least one admin.",
        )

    db.delete(target)
    db.commit()
