"""Comment / communication-module tests (RF04).

Covers the requirement discussion thread: any member may post and read; only the
author or a project admin may delete; tenant isolation and requirement scoping
give opaque 404s; and each create/delete lands in the shared audit trail (RF03)
under ``entity_type="comment"``. Uses the ``project_team`` fixture (admin +
analyst/developer/client colleagues on one project) to drive the role matrix.
"""

from __future__ import annotations

from tests.conftest import (
    auth_headers,
    project_payload,
    register,
    requirement_payload,
)


# --- helpers ---------------------------------------------------------------


def _headers(project_team, role):
    """Return the auth headers for a role in the project_team fixture."""
    if role == "admin":
        return project_team["admin"]["headers"]
    return project_team["members"][role]["headers"]


def _create_requirement(project_team) -> str:
    """Create a requirement as the admin and return its id."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    response = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=project_team["admin"]["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _post_comment(project_team, requirement_id, role, body="Looks good to me."):
    client = project_team["client"]
    project_id = project_team["project_id"]
    return client.post(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments",
        json={"body": body},
        headers=_headers(project_team, role),
    )


# --- create + list ---------------------------------------------------------


def test_member_can_post_and_list_comments(project_team):
    """Posting returns the comment; listing returns it oldest-first with author."""
    requirement_id = _create_requirement(project_team)
    client = project_team["client"]
    project_id = project_team["project_id"]

    first = _post_comment(project_team, requirement_id, "analyst", "First thought.")
    assert first.status_code == 201, first.text
    created = first.json()
    assert created["body"] == "First thought."
    assert created["author_name"] == "Analyst"
    assert created["requirement_id"] == requirement_id

    _post_comment(project_team, requirement_id, "client", "Agreed.")

    listing = client.get(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments",
        headers=_headers(project_team, "developer"),
    )
    assert listing.status_code == 200, listing.text
    bodies = [c["body"] for c in listing.json()]
    assert bodies == ["First thought.", "Agreed."]


def test_developer_and_client_can_comment(project_team):
    """The communication module is open to every member, not just writers (RF04)."""
    requirement_id = _create_requirement(project_team)
    for role in ("developer", "client"):
        resp = _post_comment(project_team, requirement_id, role)
        assert resp.status_code == 201, f"{role}: {resp.text}"


def test_blank_comment_rejected(project_team):
    """A whitespace-only body collapses to empty and fails min_length (422)."""
    requirement_id = _create_requirement(project_team)
    resp = _post_comment(project_team, requirement_id, "admin", body="   ")
    assert resp.status_code == 422, resp.text


# --- delete + permissions --------------------------------------------------


def test_author_can_delete_own_comment(project_team):
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    comment_id = _post_comment(project_team, requirement_id, "analyst").json()["id"]

    resp = client.delete(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments/{comment_id}",
        headers=_headers(project_team, "analyst"),
    )
    assert resp.status_code == 204, resp.text

    listing = client.get(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments",
        headers=_headers(project_team, "analyst"),
    )
    assert listing.json() == []


def test_admin_can_delete_others_comment(project_team):
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    comment_id = _post_comment(project_team, requirement_id, "developer").json()["id"]

    resp = client.delete(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments/{comment_id}",
        headers=_headers(project_team, "admin"),
    )
    assert resp.status_code == 204, resp.text


def test_non_author_non_admin_cannot_delete(project_team):
    """A different non-admin member gets a 403, not a delete."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    comment_id = _post_comment(project_team, requirement_id, "analyst").json()["id"]

    resp = client.delete(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments/{comment_id}",
        headers=_headers(project_team, "client"),
    )
    assert resp.status_code == 403, resp.text


# --- isolation -------------------------------------------------------------


def test_comments_hidden_from_non_member(project_team):
    """An outsider from another company gets the opaque 404, not the thread."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    _post_comment(project_team, requirement_id, "admin")

    outsider = auth_headers(
        register(client, name="Mallory", email="mallory@evil.com", company="Evil")
    )
    resp = client.get(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments",
        headers=outsider,
    )
    assert resp.status_code == 404


def test_comment_requirement_scoped_to_project(member):
    """A requirement id from another project yields a 404, not a foreign thread."""
    client, headers = member
    project_a = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    project_b = client.post(
        "/api/projects", json=project_payload(name="Other"), headers=headers
    ).json()["id"]
    req = client.post(
        f"/api/projects/{project_a}/requirements",
        json=requirement_payload(),
        headers=headers,
    ).json()

    resp = client.post(
        f"/api/projects/{project_b}/requirements/{req['id']}/comments",
        json={"body": "wrong project"},
        headers=headers,
    )
    assert resp.status_code == 404, resp.text


# --- audit trail (RF03 extension) ------------------------------------------


def test_comment_create_and_delete_recorded_in_history(project_team):
    """Posting and deleting a comment each leave a 'comment' entry in project history."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    admin_headers = _headers(project_team, "admin")

    comment_id = _post_comment(project_team, requirement_id, "admin").json()["id"]

    history = client.get(
        f"/api/projects/{project_id}/history", headers=admin_headers
    ).json()
    comment_entries = [e for e in history if e["entity_type"] == "comment"]
    assert len(comment_entries) == 1
    assert comment_entries[0]["action"] == "created"
    assert comment_entries[0]["entity_id"] == comment_id

    client.delete(
        f"/api/projects/{project_id}/requirements/{requirement_id}/comments/{comment_id}",
        headers=admin_headers,
    )
    history = client.get(
        f"/api/projects/{project_id}/history", headers=admin_headers
    ).json()
    actions = sorted(e["action"] for e in history if e["entity_type"] == "comment")
    assert actions == ["created", "deleted"]
