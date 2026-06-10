from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_membership
from app.models import Project, ProjectMembership, User, UserRole
from app.schemas import ProjectIn, ProjectOut
from app.security import get_current_user

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _with_role(project: Project, role: UserRole) -> ProjectOut:
    out = ProjectOut.model_validate(project)
    out.my_role = role
    return out


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectOut:
    project = Project(
        company_id=current_user.company_id,
        name=body.name,
        description=body.description,
        manager=body.manager,
        sponsor=body.sponsor,
        contact_email=body.contact_email,
        contact_phone=body.contact_phone,
        expected_start_date=body.expected_start_date,
        expected_end_date=body.expected_end_date,
        expected_savings=body.expected_savings,
        estimated_costs=body.estimated_costs,
        problem=body.problem,
        objective=body.objective,
        goals_metrics=body.goals_metrics,
        expected_deliverables=body.expected_deliverables,
    )
    db.add(project)
    db.add(ProjectMembership(project=project, user=current_user, role=UserRole.admin))
    db.commit()
    db.refresh(project)
    return _with_role(project, UserRole.admin)


@router.get("", response_model=list[ProjectOut])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    rows = db.execute(
        select(Project, ProjectMembership.role)
        .join(ProjectMembership, ProjectMembership.project_id == Project.id)
        .where(
            ProjectMembership.user_id == current_user.id,
            Project.company_id == current_user.company_id,
        )
        .order_by(Project.created_at.desc())
    ).all()
    return [_with_role(project, role) for (project, role) in rows]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    membership: ProjectMembership = Depends(get_membership),
) -> ProjectOut:
    return _with_role(membership.project, membership.role)
