from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import build_changes, record_audit
from app.db import get_db
from app.deps import get_member_project, get_membership, require_role
from app.models import (
    REQUIREMENT_CODE_PREFIXES,
    AuditAction,
    Project,
    ProjectMembership,
    Requirement,
    RequirementPriority,
    RequirementStatus,
    RequirementType,
    User,
    UserRole,
)
from app.schemas import (
    RequirementIn,
    RequirementOut,
    RequirementStatusUpdate,
    RequirementUpdate,
)
from app.security import get_current_user

router = APIRouter(
    prefix="/api/projects/{project_id}/requirements", tags=["requirements"]
)

_REQUIREMENT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Requirement not found.",
)

_STATUS_LABELS: dict[RequirementStatus, str] = {
    RequirementStatus.draft: "Rascunho",
    RequirementStatus.in_review: "Em revisão",
    RequirementStatus.approved: "Aprovado",
    RequirementStatus.rejected: "Rejeitado",
    RequirementStatus.changes_requested: "Mudanças solicitadas",
}

_STATUS_TRANSITIONS: dict[RequirementStatus, dict[RequirementStatus, frozenset[UserRole]]] = {
    RequirementStatus.draft: {
        RequirementStatus.in_review: frozenset({UserRole.admin, UserRole.analyst}),
    },
    RequirementStatus.in_review: {
        RequirementStatus.approved: frozenset({UserRole.admin, UserRole.client}),
        RequirementStatus.rejected: frozenset({UserRole.admin, UserRole.client}),
        RequirementStatus.changes_requested: frozenset(
            {UserRole.admin, UserRole.client}
        ),
    },
    RequirementStatus.changes_requested: {
        RequirementStatus.in_review: frozenset({UserRole.admin, UserRole.analyst}),
    },
    RequirementStatus.rejected: {
        RequirementStatus.draft: frozenset({UserRole.admin}),
    },
    RequirementStatus.approved: {
        RequirementStatus.draft: frozenset({UserRole.admin}),
    },
}


@router.post("", response_model=RequirementOut, status_code=status.HTTP_201_CREATED)
def create_requirement(
    body: RequirementIn,
    membership: ProjectMembership = Depends(
        require_role(UserRole.admin, UserRole.analyst)
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Requirement:
    project = membership.project
    req_type = RequirementType(body.type)
    req_priority = RequirementPriority(body.priority)

    count = db.scalar(
        select(func.count())
        .select_from(Requirement)
        .where(Requirement.project_id == project.id, Requirement.type == req_type)
    )
    prefix = REQUIREMENT_CODE_PREFIXES[req_type]
    code = prefix + str(count + 1).zfill(2)

    requirement = Requirement(
        project_id=project.id,
        author_id=current_user.id,
        code=code,
        status=RequirementStatus.draft,
        type=req_type,
        priority=req_priority,
        title=body.title,
        description=body.description,
        actor=body.actor,
        acceptance_criteria=body.acceptance_criteria,
        business_rules=body.business_rules,
        dependencies=body.dependencies,
    )
    db.add(requirement)
    try:
        db.flush()
        record_audit(
            db,
            project_id=project.id,
            entity_type="requirement",
            entity_id=requirement.id,
            actor_id=current_user.id,
            action=AuditAction.created,
            summary=f"Requisito {code} criado",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if "uq_requirement_project_code" not in str(exc.orig):
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A requirement with this code already exists; please retry.",
        )

    db.refresh(requirement)
    return requirement


@router.patch("/{requirement_id}", response_model=RequirementOut)
def update_requirement(
    requirement_id: uuid.UUID,
    body: RequirementUpdate,
    membership: ProjectMembership = Depends(
        require_role(UserRole.admin, UserRole.analyst)
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Requirement:
    project = membership.project

    requirement = db.scalar(
        select(Requirement).where(
            Requirement.id == requirement_id,
            Requirement.project_id == project.id,
        )
    )
    if requirement is None:
        raise _REQUIREMENT_NOT_FOUND

    updates = body.model_dump(exclude_unset=True)

    old: dict = {}
    new: dict = {}
    for field, value in updates.items():
        if field == "priority" and value is not None:
            value = RequirementPriority(value)
        current = getattr(requirement, field)
        old[field] = current.value if hasattr(current, "value") else current
        new[field] = value.value if hasattr(value, "value") else value
        setattr(requirement, field, value)

    diff = build_changes(old, new)
    if diff:
        record_audit(
            db,
            project_id=project.id,
            entity_type="requirement",
            entity_id=requirement.id,
            actor_id=current_user.id,
            action=AuditAction.updated,
            summary=f"Requisito {requirement.code} atualizado",
            changes=diff,
        )
        db.commit()
        db.refresh(requirement)

    return requirement


@router.get("", response_model=list[RequirementOut])
def list_requirements(
    project: Project = Depends(get_member_project),
    db: Session = Depends(get_db),
) -> list[Requirement]:
    requirements = db.scalars(
        select(Requirement)
        .where(Requirement.project_id == project.id)
        .order_by(Requirement.code)
    ).all()
    return list(requirements)


@router.post("/{requirement_id}/status", response_model=RequirementOut)
def transition_requirement_status(
    requirement_id: uuid.UUID,
    body: RequirementStatusUpdate,
    membership: ProjectMembership = Depends(get_membership),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Requirement:
    requirement = db.scalar(
        select(Requirement).where(
            Requirement.id == requirement_id,
            Requirement.project_id == membership.project_id,
        )
    )
    if requirement is None:
        raise _REQUIREMENT_NOT_FOUND

    current = requirement.status
    target = RequirementStatus(body.status)

    allowed_targets = _STATUS_TRANSITIONS.get(current, {})
    if target not in allowed_targets:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot change status from {_STATUS_LABELS[current]} to "
                f"{_STATUS_LABELS[target]}."
            ),
        )

    if membership.role not in allowed_targets[target]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to do this.",
        )

    requirement.status = target
    summary = f"Status: {_STATUS_LABELS[current]} → {_STATUS_LABELS[target]}"
    if body.note:
        summary = f"{summary} — {body.note}"

    record_audit(
        db,
        project_id=membership.project_id,
        entity_type="requirement",
        entity_id=requirement.id,
        actor_id=current_user.id,
        action=AuditAction.status_changed,
        summary=summary,
        changes={"status": {"old": current.value, "new": target.value}},
    )
    db.commit()
    db.refresh(requirement)
    return requirement
