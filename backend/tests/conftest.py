"""Pytest fixtures: an isolated in-memory SQLite app per test.

These tests exercise app logic (tenant isolation, code numbering, validation),
not Postgres specifics, so SQLite keeps them fast and self-contained. SQLAlchemy
maps the models' Uuid/Numeric/Date/Enum columns onto SQLite transparently, so the
same ORM and routers run unchanged. A StaticPool makes the whole test share one
in-memory connection (otherwise each connection would see a different empty DB),
and ``get_db`` is overridden to hand out sessions bound to that engine.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base


@pytest.fixture
def client():
    """A TestClient backed by a fresh in-memory SQLite database.

    Function-scoped: the schema is created before the test and dropped after, so
    every test starts from an empty database and stays independent.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)


# --- request helpers -------------------------------------------------------

def register(
    client: TestClient,
    *,
    name: str = "Ada Lovelace",
    email: str = "ada@example.com",
    company: str = "Acme",
    role: str = "Analyst",
    password: str = "password123",
) -> str:
    """Register a user and return their bearer token (TokenOut.access_token)."""
    response = client.post(
        "/api/register",
        json={
            "name": name,
            "email": email,
            "company": company,
            "role": role,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    # Register sets a session cookie, and TestClient (httpx) persists cookies
    # across requests. Since get_current_user reads the cookie before the
    # Authorization header, a leftover cookie would make every later request act
    # as the last-registered user — silently breaking the multi-user isolation
    # tests. Clear it so the per-user Bearer headers drive identity.
    client.cookies.clear()
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    """Bearer auth headers; get_current_user falls back to this header in tests."""
    return {"Authorization": f"Bearer {token}"}


def project_payload(**overrides) -> dict:
    """A minimal valid ProjectIn body (only the required charter fields)."""
    payload = {
        "name": "Onboarding revamp",
        "manager": "Grace Hopper",
        "sponsor": "Alan Turing",
        "contact_email": "sponsor@example.com",
        "problem": "Signup drop-off is too high.",
        "objective": "Reduce time-to-first-value.",
    }
    payload.update(overrides)
    return payload


def requirement_payload(**overrides) -> dict:
    """A minimal valid RequirementIn body (only the required form fields)."""
    payload = {
        "title": "Email login",
        "description": "User logs in with email and password.",
        "type": "functional",
        "priority": "medium",
        "actor": "Registered user",
        "acceptance_criteria": "Valid credentials grant access.",
    }
    payload.update(overrides)
    return payload


def user_id_of(client: TestClient, headers: dict[str, str]) -> str:
    """Return the caller's own user id via GET /api/me (as the API serializes it)."""
    response = client.get("/api/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["id"]


def add_project_member(
    client: TestClient,
    admin_headers: dict[str, str],
    project_id: str,
    user_id: str,
    role: str,
) -> dict:
    """Add a company colleague to a project via the real POST .../members route.

    Asserts the 201 so a fixture wiring mistake fails loudly. Returns the
    MemberOut body.
    """
    response = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": str(user_id), "role": role},
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- convenience fixtures --------------------------------------------------

@pytest.fixture
def member(client):
    """Register a default user and return ``(client, headers)`` ready to call."""
    token = register(client)
    return client, auth_headers(token)


@pytest.fixture
def project_team(client):
    """An admin-owned project with one colleague per non-admin role, same company.

    The creator is auto-admin; the analyst/developer/client colleagues are added
    through the real ``POST .../members`` route (so the fixture itself exercises
    add-member). Returns a dict::

        {
            "client": <TestClient>,
            "project_id": <str>,
            "company": "Acme",
            "admin": {"headers": ..., "user_id": ...},
            "members": {
                "analyst":   {"headers": ..., "user_id": ...},
                "developer": {"headers": ..., "user_id": ...},
                "client":    {"headers": ..., "user_id": ...},
            },
        }
    """
    company = "Acme"
    admin_headers = auth_headers(
        register(client, name="Admin", email="admin@acme.com", company=company)
    )
    admin_id = user_id_of(client, admin_headers)
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=admin_headers
    ).json()["id"]

    members: dict[str, dict] = {}
    for role in ("analyst", "developer", "client"):
        headers = auth_headers(
            register(
                client,
                name=role.capitalize(),
                email=f"{role}@acme.com",
                company=company,
            )
        )
        user_id = user_id_of(client, headers)
        add_project_member(client, admin_headers, project_id, user_id, role)
        members[role] = {"headers": headers, "user_id": user_id}

    return {
        "client": client,
        "project_id": project_id,
        "company": company,
        "admin": {"headers": admin_headers, "user_id": admin_id},
        "members": members,
    }
