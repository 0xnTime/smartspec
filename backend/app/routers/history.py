from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_membership
from app.models import AuditLog, ProjectMembership
from app.schemas import AuditLogOut

router = APIRouter(prefix="/api/projects/{project_id}", tags=["history"])


def _to_out(row: AuditLog) -> AuditLogOut:
    return AuditLogOut(
        id=row.id,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        actor_id=row.actor_id,
        actor_name=row.actor.name,
        action=row.action,
        summary=row.summary,
        changes=row.changes,
        created_at=row.created_at,
    )


@router.get("/history", response_model=list[AuditLogOut])
def project_history(
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.project_id == membership.project_id)
        .order_by(AuditLog.created_at.desc())
    ).all()
    return [_to_out(r) for r in rows]


@router.get("/requirements/{requirement_id}/history", response_model=list[AuditLogOut])
def requirement_history(
    requirement_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.project_id == membership.project_id,
            AuditLog.entity_type == "requirement",
            AuditLog.entity_id == requirement_id,
        )
        .order_by(AuditLog.created_at.desc())
    ).all()
    return [_to_out(r) for r in rows]
