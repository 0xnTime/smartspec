"""Automated ERS generation tests (RF06).

Cover the route end-to-end (membership guard, content type, PDF body) plus a
couple of direct ``build_ers_pdf`` unit tests for the document builder's
robustness against empty optional fields and XML-special characters in user text
— the cases hardest to reach reliably through the schema-validated API.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.ers import build_ers_pdf
from app.models import (
    RequirementPriority,
    RequirementStatus,
    RequirementType,
)
from tests.conftest import (
    auth_headers,
    project_payload,
    register,
    requirement_payload,
)


def _create_requirement(client, headers, project_id, **overrides):
    response = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(**overrides),
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_member_can_download_pdf(project_team):
    """A project member gets a real PDF: application/pdf, attachment, %PDF body."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = project_team["admin"]["headers"]

    response = client.get(f"/api/projects/{project_id}/ers", headers=headers)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    disposition = response.headers["content-disposition"]
    assert "attachment" in disposition
    assert disposition.endswith('.pdf"')
    body = response.content
    # A non-trivial PDF: the magic header and a meaningful size.
    assert body.startswith(b"%PDF")
    assert len(body) > 1000


def test_any_member_role_can_download(project_team):
    """Not just admins — a developer (read-only elsewhere) can still download."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = project_team["members"]["developer"]["headers"]

    response = client.get(f"/api/projects/{project_id}/ers", headers=headers)

    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF")


def test_non_member_is_rejected(project_team):
    """An authenticated user who isn't on the project gets the opaque 404."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    outsider = auth_headers(
        register(
            client,
            name="Outsider",
            email="outsider@acme.com",
            company=project_team["company"],
        )
    )

    response = client.get(f"/api/projects/{project_id}/ers", headers=outsider)

    assert response.status_code == 404, response.text


def test_empty_project_still_produces_valid_pdf(member):
    """A project with zero requirements yields a valid (header-only) PDF, not an error."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    response = client.get(f"/api/projects/{project_id}/ers", headers=headers)

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_requirements_appear_in_pdf(member):
    """A created requirement's code is rendered into the document stream."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    created = _create_requirement(client, headers, project_id)

    response = client.get(f"/api/projects/{project_id}/ers", headers=headers)

    assert response.status_code == 200, response.text
    # build_ers_pdf pins page content uncompressed, so the requirement's generated
    # code (e.g. RF01) appears verbatim in the PDF byte stream.
    assert created["code"].encode() in response.content


def test_status_filter_returns_valid_pdf(member):
    """?status=approved still produces a valid PDF even when nothing is approved."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    _create_requirement(client, headers, project_id)  # stays in draft

    response = client.get(
        f"/api/projects/{project_id}/ers?status=approved", headers=headers
    )

    assert response.status_code == 200, response.text
    assert response.content.startswith(b"%PDF")


# --- builder unit tests (no DB / HTTP) -------------------------------------

def _fake_project(**overrides):
    """A duck-typed project carrying just the charter attributes the builder reads."""
    base = dict(
        name="Projeto <Teste> & Cia",
        description=None,
        manager="Grace Hopper",
        sponsor="Alan Turing",
        contact_email="sponsor@example.com",
        contact_phone=None,
        expected_start_date=None,
        expected_end_date=None,
        expected_savings=None,
        estimated_costs=None,
        problem="Conversão < 5% & queda no funil.",
        objective="Aumentar a ativação.",
        goals_metrics=None,
        expected_deliverables=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _fake_requirement(**overrides):
    base = dict(
        code="RF01",
        title="Login & acesso",
        description="Usuário faz login com email <e> senha.",
        type=RequirementType.functional,
        status=RequirementStatus.draft,
        priority=RequirementPriority.medium,
        actor="Usuário registrado",
        acceptance_criteria="Credenciais válidas concedem acesso.",
        business_rules=None,
        dependencies=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_build_ers_pdf_escapes_special_chars_and_empty_fields():
    """The builder survives XML-special chars and None optionals without raising."""
    pdf = build_ers_pdf(_fake_project(), [_fake_requirement()])

    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_build_ers_pdf_empty_requirements():
    """An empty requirement list yields a valid PDF (the empty-project path)."""
    pdf = build_ers_pdf(_fake_project(), [])

    assert pdf.startswith(b"%PDF")
