from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_membership
from app.ers import build_ers_pdf
from app.models import ProjectMembership, Requirement, RequirementStatus

router = APIRouter(prefix="/api/projects/{project_id}", tags=["ers"])


def _attachment_filename(project_name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", project_name).strip("-")
    slug = slug[:60] or "projeto"
    return f"ERS-{slug}.pdf"


@router.get("/ers")
def download_ers(
    status: RequirementStatus | None = Query(
        default=None,
        description=(
            "Optional filter. Omit for the full spec (all requirements, each "
            "labelled with its status); pass e.g. ?status=approved for an "
            "approved-only document."
        ),
    ),
    membership: ProjectMembership = Depends(get_membership),
    db: Session = Depends(get_db),
) -> Response:
    project = membership.project

    stmt = select(Requirement).where(Requirement.project_id == project.id)
    if status is not None:
        stmt = stmt.where(Requirement.status == status)
    stmt = stmt.order_by(Requirement.code)
    requirements = list(db.scalars(stmt).all())

    pdf_bytes = build_ers_pdf(project, requirements, only_status=status)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{_attachment_filename(project.name)}"'
            )
        },
    )
