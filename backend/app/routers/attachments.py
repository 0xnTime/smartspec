from __future__ import annotations

import re
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, storage
from app.audit import record_audit
from app.db import get_db
from app.deps import get_membership
from app.models import (
    Attachment,
    AuditAction,
    ProjectMembership,
    Requirement,
    User,
    UserRole,
)
from app.schemas import AttachmentOut
from app.security import get_current_user

router = APIRouter(
    prefix="/api/projects/{project_id}/requirements/{requirement_id}/attachments",
    tags=["attachments"],
)

_REQUIREMENT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Requirement not found.",
)

_ATTACHMENT_NOT_FOUND = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Attachment not found.",
)

_UNSAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_filename(name: str | None) -> str:
    """Reduce a client filename to a safe basename (never trusted for the key)."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    base = _UNSAFE_NAME_RE.sub("_", base).strip("._") or "arquivo"
    return base[:255]


def _to_out(attachment: Attachment, uploaded_by_name: str) -> AttachmentOut:
    return AttachmentOut(
        id=attachment.id,
        requirement_id=attachment.requirement_id,
        uploaded_by_id=attachment.uploaded_by_id,
        uploaded_by_name=uploaded_by_name,
        filename=attachment.filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        created_at=attachment.created_at,
        updated_at=attachment.updated_at,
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


@router.post("", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
def upload_attachment(
    requirement_id: uuid.UUID,
    file: UploadFile = File(...),
    membership: ProjectMembership = Depends(get_membership),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AttachmentOut:
    requirement = _get_requirement(requirement_id, membership.project_id, db)

    file.file.seek(0, 2)
    size_bytes = file.file.tell()
    file.file.seek(0)
    if size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo vazio.",
        )
    if size_bytes > config.MAX_ATTACHMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Arquivo excede o limite de "
                f"{config.MAX_ATTACHMENT_BYTES // (1024 * 1024)} MB."
            ),
        )

    filename = _safe_filename(file.filename)
    content_type = file.content_type or "application/octet-stream"
    storage_key = (
        f"projects/{membership.project_id}/requirements/{requirement.id}/"
        f"{uuid.uuid4()}-{filename}"
    )
    storage.put_object(storage_key, file.file, content_type)

    attachment = Attachment(
        project_id=membership.project_id,
        requirement_id=requirement.id,
        uploaded_by_id=current_user.id,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        storage_key=storage_key,
    )
    db.add(attachment)
    db.flush()
    record_audit(
        db,
        project_id=membership.project_id,
        entity_type="attachment",
        entity_id=attachment.id,
        actor_id=current_user.id,
        action=AuditAction.created,
        summary=f"Anexo “{filename}” em {requirement.code}",
    )
    db.commit()
    db.refresh(attachment)
    return _to_out(attachment, current_user.name)


@router.get("", response_model=list[AttachmentOut])
def list_attachments(
    requirement_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> list[AttachmentOut]:
    _get_requirement(requirement_id, membership.project_id, db)

    attachments = db.scalars(
        select(Attachment)
        .where(
            Attachment.project_id == membership.project_id,
            Attachment.requirement_id == requirement_id,
        )
        .order_by(Attachment.created_at)
    ).all()
    return [_to_out(a, a.uploaded_by.name) for a in attachments]


def _get_attachment(
    attachment_id: uuid.UUID,
    requirement_id: uuid.UUID,
    project_id: uuid.UUID,
    db: Session,
) -> Attachment:
    """Load an attachment scoped by project + requirement, or opaque 404."""
    attachment = db.scalar(
        select(Attachment).where(
            Attachment.id == attachment_id,
            Attachment.requirement_id == requirement_id,
            Attachment.project_id == project_id,
        )
    )
    if attachment is None:
        raise _ATTACHMENT_NOT_FOUND
    return attachment


@router.get("/{attachment_id}")
def download_attachment(
    requirement_id: uuid.UUID,
    attachment_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    _get_requirement(requirement_id, membership.project_id, db)
    attachment = _get_attachment(
        attachment_id, requirement_id, membership.project_id, db
    )
    url = storage.presigned_get_url(attachment.storage_key)
    return RedirectResponse(url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    requirement_id: uuid.UUID,
    attachment_id: uuid.UUID,
    membership: ProjectMembership = Depends(get_membership),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    attachment = _get_attachment(
        attachment_id, requirement_id, membership.project_id, db
    )

    if (
        attachment.uploaded_by_id != current_user.id
        and membership.role != UserRole.admin
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have permission to do this.",
        )

    requirement = _get_requirement(requirement_id, membership.project_id, db)
    storage_key = attachment.storage_key
    record_audit(
        db,
        project_id=membership.project_id,
        entity_type="attachment",
        entity_id=attachment.id,
        actor_id=current_user.id,
        action=AuditAction.deleted,
        summary=f"Anexo “{attachment.filename}” removido de {requirement.code}",
    )
    db.delete(attachment)
    db.commit()
    storage.delete_object(storage_key)
