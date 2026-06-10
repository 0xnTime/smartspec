from __future__ import annotations

import logging

from fastapi import FastAPI

from app.routers import (
    attachments,
    auth,
    comments,
    company,
    ers,
    events,
    history,
    members,
    projects,
    requirements,
)
app = FastAPI(title="Plataforma de Requisitos API")

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(requirements.router)
app.include_router(company.router)
app.include_router(members.router)
app.include_router(history.router)
app.include_router(comments.router)
app.include_router(ers.router)
app.include_router(attachments.router)
app.include_router(events.router)

@app.on_event("startup")
def _ensure_attachment_bucket() -> None:
    from app import storage

    try:
        storage.ensure_bucket()
    except Exception:  # pragma: no cover 
        logging.getLogger(__name__).warning(
            "Could not ensure attachments bucket at startup; "
            "it will be created on first upload.",
            exc_info=True,
        )
