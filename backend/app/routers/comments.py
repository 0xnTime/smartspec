from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.db import get_db
from app.deps import get_membership
from app.models import (
    AuditAction,
    Comment,
    ProjectMembership,
    Requirement,
    User,
    UserRole,
)
from app.schemas import CommentIn, CommentOut
from app.security import get_current_user

router = APIRouter(
    prefix="/api/projects/{project_id}/requirements/{requirement_id}/comments",
    tags=["comments"],
)

_REQUIREMENT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Requirement not found.",
)

_COMMENT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Comment not found.",
)


def _to_out(comment: Comment, author_name: str) -> CommentOut:
    return CommentOut(
        id=comment.id,
        requirement_id=comment.requirement_id,
        author_id=comment.author_id,
        author_name=author_name,
        body=comment.body,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


def _get_requirement(
    requirement_id: uuid.UUID,
    project_id: uuid.UUID,
    db: Session,
) -> Requirement:
    requirement = db.scalar(
        select(Requirement).where(
            Requirement.id == requirement_id,
            Requirement.project_id == project_id,
        )
    )
    if requirement is None:
        raise _REQUIREMENT_NOT_FOUND
    return requirement


@router.post("", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def create_comment(
    requirement_id: uuid.UUID,
    body: CommentIn,
    membership: ProjectMembership = Depends(get_membership),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CommentOut:
    requirement = _get_requirement(requirement_id, membership.project_id, db)

    comment = Comment(
        project_id=membership.project_id,
        requirement_id=requirement.id,
        author_id=current_user.id,
        body=body.body,
    )
    db.add(comment)
    db.flush()
    record_audit(
        db,
        project_id=membership.project_id,
        entity_type="comment",
        entity_id=comment.id,
        actor_id=current_user.id,
        action=AuditAction.created,
        summary=f"Comentário em {requirement.code}",
    )
    db.commit()
    db.refresh(comment)
    return _to_out(comment, current_user.name)


@router.get("", response_model=list[CommentOut])
def list_comments(
    requirement_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> list[CommentOut]:
    _get_requirement(requirement_id, membership.project_id, db)

    comments = db.scalars(
        select(Comment)
        .where(
            Comment.project_id == membership.project_id,
            Comment.requirement_id == requirement_id,
        )
        .order_by(Comment.created_at)
    ).all()
    return [_to_out(c, c.author.name) for c in comments]


@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    requirement_id: uuid.UUID,
    comment_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    comment = db.scalar(
        select(Comment).where(
            Comment.id == comment_id,
            Comment.requirement_id == requirement_id,
            Comment.project_id == membership.project_id,
        )
    )
    if comment is None:
        raise _COMMENT_NOT_FOUND

    if comment.author_id != current_user.id and membership.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to do this.",
        )

    requirement = _get_requirement(requirement_id, membership.project_id, db)
    record_audit(
        db,
        project_id=membership.project_id,
        entity_type="comment",
        entity_id=comment.id,
        actor_id=current_user.id,
        action=AuditAction.deleted,
        summary=f"Comentário removido de {requirement.code}",
    )
    db.delete(comment)
    db.commit()
