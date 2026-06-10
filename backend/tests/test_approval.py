"""Validation & approval flow tests (RF05).

Exercises the requirement status state-machine: the valid-transition map, the
per-transition role authorization, the audit ``status_changed`` entry, and the
404 for an unknown requirement. Uses the ``project_team`` fixture (admin +
analyst/developer/client colleagues on one project) to drive the role matrix.

Transition + role matrix under test (see _STATUS_TRANSITIONS in the router):

    draft              -> in_review           : admin, analyst
    in_review          -> approved            : admin, client
    in_review          -> rejected            : admin, client
    in_review          -> changes_requested   : admin, client
    changes_requested  -> in_review           : admin, analyst
    rejected           -> draft               : admin
    approved           -> draft               : admin
"""

from __future__ import annotations

import uuid

import pytest

from tests.conftest import requirement_payload


# --- helpers ---------------------------------------------------------------


def _headers(project_team, role):
    """Return the auth headers for a role in the project_team fixture."""
    if role == "admin":
        return project_team["admin"]["headers"]
    return project_team["members"][role]["headers"]


def _create_requirement(project_team) -> str:
    """Create a draft requirement as the admin and return its id."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    response = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=project_team["admin"]["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _set_status(project_team, requirement_id, role, target, **kwargs):
    """POST the status-transition endpoint as ``role`` and return the response."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    return client.post(
        f"/api/projects/{project_id}/requirements/{requirement_id}/status",
        json={"status": target, **kwargs},
        headers=_headers(project_team, role),
    )


# --- valid transition + audit ----------------------------------------------


@pytest.mark.parametrize("role", ["admin", "analyst"])
def test_submit_for_review_updates_status(project_team, role):
    """draft -> in_review by an allowed role (admin, analyst) returns the new status."""
    requirement_id = _create_requirement(project_team)
    response = _set_status(project_team, requirement_id, role, "in_review")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_review"


def test_submit_for_review_records_status_changed_audit(project_team):
    """A valid transition writes a status_changed entry to the requirement history."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    requirement_id = _create_requirement(project_team)

    _set_status(project_team, requirement_id, "analyst", "in_review", note="Pronto").raise_for_status()

    history = client.get(
        f"/api/projects/{project_id}/requirements/{requirement_id}/history",
        headers=project_team["admin"]["headers"],
    )
    assert history.status_code == 200, history.text
    entries = history.json()
    # Both the create and the status change land with the same created_at in the
    # in-memory SQLite, so don't rely on tie ordering — locate by action instead.
    changed = [e for e in entries if e["action"] == "status_changed"]
    assert len(changed) == 1
    entry = changed[0]
    assert entry["changes"] == {"status": {"old": "draft", "new": "in_review"}}
    # Portuguese labels in the summary; the optional note is folded in.
    assert "Rascunho" in entry["summary"]
    assert "Em revisão" in entry["summary"]
    assert "Pronto" in entry["summary"]
    assert any(e["action"] == "created" for e in entries)


# --- invalid transition (409) ----------------------------------------------


def test_skip_to_approved_is_409(project_team):
    """draft -> approved is not a legal move (must go via in_review) -> 409."""
    requirement_id = _create_requirement(project_team)
    response = _set_status(project_team, requirement_id, "admin", "approved")
    assert response.status_code == 409, response.text


def test_no_op_same_status_is_409(project_team):
    """A transition to the current status is not in the map -> 409."""
    requirement_id = _create_requirement(project_team)
    response = _set_status(project_team, requirement_id, "admin", "draft")
    assert response.status_code == 409, response.text


# --- role authorization (403) ----------------------------------------------


@pytest.mark.parametrize("role", ["developer", "client"])
def test_submit_for_review_forbidden_roles_are_403(project_team, role):
    """Submitting for review is admin/analyst-only; developer & client get 403."""
    requirement_id = _create_requirement(project_team)
    response = _set_status(project_team, requirement_id, role, "in_review")
    assert response.status_code == 403, response.text


@pytest.mark.parametrize("role", ["analyst", "developer"])
def test_approve_forbidden_roles_are_403(project_team, role):
    """Approving is admin/client-only; analyst & developer get 403."""
    requirement_id = _create_requirement(project_team)
    _set_status(project_team, requirement_id, "admin", "in_review").raise_for_status()
    response = _set_status(project_team, requirement_id, role, "approved")
    assert response.status_code == 403, response.text


# --- approver decisions from in_review -------------------------------------


@pytest.mark.parametrize("approver", ["admin", "client"])
@pytest.mark.parametrize("decision", ["approved", "rejected", "changes_requested"])
def test_review_decisions_by_approver(project_team, approver, decision):
    """From in_review the approver (admin or client) may approve / reject / request changes."""
    requirement_id = _create_requirement(project_team)
    _set_status(project_team, requirement_id, "admin", "in_review").raise_for_status()
    response = _set_status(project_team, requirement_id, approver, decision)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == decision


def test_resubmit_after_changes_requested(project_team):
    """changes_requested -> in_review (resubmit) is allowed for the analyst."""
    requirement_id = _create_requirement(project_team)
    _set_status(project_team, requirement_id, "admin", "in_review").raise_for_status()
    _set_status(project_team, requirement_id, "client", "changes_requested").raise_for_status()
    response = _set_status(project_team, requirement_id, "analyst", "in_review")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "in_review"


def test_reopen_rejected_requires_admin(project_team):
    """rejected -> draft (reopen) is admin-only: analyst is 403, admin succeeds."""
    requirement_id = _create_requirement(project_team)
    _set_status(project_team, requirement_id, "admin", "in_review").raise_for_status()
    _set_status(project_team, requirement_id, "client", "rejected").raise_for_status()

    assert _set_status(project_team, requirement_id, "analyst", "draft").status_code == 403
    reopened = _set_status(project_team, requirement_id, "admin", "draft")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "draft"


# --- unknown requirement (404) ---------------------------------------------


def test_status_on_unknown_requirement_is_404(project_team):
    """A status change targeting a non-existent requirement id is an opaque 404."""
    response = _set_status(project_team, uuid.uuid4(), "admin", "in_review")
    assert response.status_code == 404, response.text


def test_status_on_requirement_from_another_project_is_404(client):
    """A requirement id belonging to another project is 404 (tenant isolation)."""
    from tests.conftest import auth_headers, project_payload, register

    # Project A with a requirement.
    a_headers = auth_headers(register(client, email="a@acme.com", company="Acme"))
    project_a = client.post(
        "/api/projects", json=project_payload(), headers=a_headers
    ).json()["id"]
    req_a = client.post(
        f"/api/projects/{project_a}/requirements",
        json=requirement_payload(),
        headers=a_headers,
    ).json()["id"]

    # Project B (same admin) — try to transition A's requirement through B's path.
    project_b = client.post(
        "/api/projects", json=project_payload(name="Other"), headers=a_headers
    ).json()["id"]
    response = client.post(
        f"/api/projects/{project_b}/requirements/{req_a}/status",
        json={"status": "in_review"},
        headers=a_headers,
    )
    assert response.status_code == 404, response.text
