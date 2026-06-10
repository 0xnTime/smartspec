"""Audit-trail tests (RF03): create records history, reads are membership-guarded."""

from __future__ import annotations

from tests.conftest import (
    auth_headers,
    project_payload,
    register,
    requirement_payload,
)


def test_create_requirement_records_audit(member):
    """Creating a requirement leaves one 'created' entry in project + req history."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    created = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    req = created.json()

    history = client.get(f"/api/projects/{project_id}/history", headers=headers)
    assert history.status_code == 200, history.text
    entries = history.json()
    assert len(entries) == 1
    entry = entries[0]
    assert entry["action"] == "created"
    assert entry["entity_type"] == "requirement"
    assert entry["entity_id"] == req["id"]
    assert entry["actor_name"] == "Ada Lovelace"
    assert req["code"] in entry["summary"]

    req_history = client.get(
        f"/api/projects/{project_id}/requirements/{req['id']}/history",
        headers=headers,
    )
    assert req_history.status_code == 200, req_history.text
    assert len(req_history.json()) == 1


def test_history_hidden_from_non_member(member):
    """A user from another company gets the opaque 404, not the trail."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    outsider = auth_headers(
        register(client, name="Mallory", email="mallory@evil.com", company="Evil")
    )
    resp = client.get(f"/api/projects/{project_id}/history", headers=outsider)
    assert resp.status_code == 404


def test_requirement_history_scoped_to_project(member):
    """A requirement id queried under the wrong project yields [], not a leak."""
    client, headers = member
    project_a = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    project_b = client.post(
        "/api/projects", json=project_payload(name="Other project"), headers=headers
    ).json()["id"]
    req = client.post(
        f"/api/projects/{project_a}/requirements",
        json=requirement_payload(),
        headers=headers,
    ).json()

    resp = client.get(
        f"/api/projects/{project_b}/requirements/{req['id']}/history",
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == []
