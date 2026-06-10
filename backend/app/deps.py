from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Project, ProjectMembership, User, UserRole
from app.security import get_current_user

_PROJECT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Project not found.",
)


def get_membership(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectMembership:
 
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None or project.company_id != current_user.company_id:
        raise _PROJECT_NOT_FOUND

    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == current_user.id,
        )
    )
    if membership is None:
        raise _PROJECT_NOT_FOUND

    return membership


def get_member_project(
    membership: ProjectMembership = Depends(get_membership),
) -> Project:
  
    return membership.project


def require_role(*allowed: UserRole):
    def _dep(
        membership: ProjectMembership = Depends(get_membership),
    ) -> ProjectMembership:
        if membership.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have permission to do this.",
            )
        return membership

    return _dep
