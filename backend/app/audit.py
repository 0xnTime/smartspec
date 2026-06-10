from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditAction, AuditLog


def record_audit(
    db: Session,
    *,
    project_id: uuid.UUID,
    entity_type: str,
    entity_id: uuid.UUID,
    actor_id: uuid.UUID,
    action: AuditAction,
    summary: str,
    changes: dict[str, Any] | None = None,
) -> AuditLog:

    entry = AuditLog(
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        action=action,
        summary=summary,
        changes=changes,
    )
    db.add(entry)
    return entry


def build_changes(
    old: dict[str, Any], new: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    diff: dict[str, dict[str, Any]] = {}
    for field, new_value in new.items():
        old_value = old.get(field)
        if old_value != new_value:
            diff[field] = {"old": old_value, "new": new_value}
    return diff
