from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import EVENTS_MAX_BATCH
from app.db import get_db
from app.deps import get_membership
from app.models import AuditLog, ProjectMembership
from app.schemas import AuditLogOut, EventBatchOut

router = APIRouter(prefix="/api/projects/{project_id}", tags=["events"])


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


@router.get("/events", response_model=EventBatchOut)
def get_events(
    since: datetime | None = None,
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> EventBatchOut:
    if since is None:
        cursor = db.scalar(
            select(func.max(AuditLog.created_at)).where(
                AuditLog.project_id == membership.project_id
            )
        )
        if cursor is None:
            cursor = db.scalar(select(func.now()))
        return EventBatchOut(cursor=cursor, events=[])

    rows = db.scalars(
        select(AuditLog)
        .where(
            AuditLog.project_id == membership.project_id,
            AuditLog.created_at > since,
        )
        .order_by(AuditLog.created_at.asc())
        .limit(EVENTS_MAX_BATCH)
    ).all()

    cursor = rows[-1].created_at if rows else since
    return EventBatchOut(cursor=cursor, events=[_to_out(r) for r in rows])
