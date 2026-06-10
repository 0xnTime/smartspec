"""RF02 edit tests: business_rule type, partial PATCH, audit diff, and authz."""

from __future__ import annotations

from tests.conftest import project_payload, requirement_payload


def _make_requirement(client, headers, **overrides):
    """Create a project + one requirement; return (project_id, requirement json)."""
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    created = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(**overrides),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    return project_id, created.json()


def test_business_rule_requirement_gets_rb_code(member):
    """A business_rule requirement is now accepted and numbered with the RB prefix."""
    client, headers = member
    _, body = _make_requirement(client, headers, type="business_rule")
    assert body["type"] == "business_rule"
    assert body["code"] == "RB01"


def test_patch_updates_fields(member):
    """PATCH applies the sent fields and returns the new values; code/type unchanged."""
    client, headers = member
    project_id, req = _make_requirement(client, headers)
    url = f"/api/projects/{project_id}/requirements/{req['id']}"

    response = client.patch(
        url,
        json={"title": "Login por e-mail", "priority": "high"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "Login por e-mail"
    assert body["priority"] == "high"
    # Untouched fields and the immutable code/type are preserved.
    assert body["description"] == req["description"]
    assert body["code"] == req["code"]
    assert body["type"] == req["type"]


def test_patch_clears_optional_with_null(member):
    """An explicit null on an optional field clears it (partial-update semantics)."""
    client, headers = member
    project_id, req = _make_requirement(
        client, headers, business_rules="Apenas em horário comercial."
    )
    url = f"/api/projects/{project_id}/requirements/{req['id']}"

    response = client.patch(url, json={"business_rules": None}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["business_rules"] is None


def test_patch_records_updated_audit_entry(member):
    """The PATCH leaves an 'updated' audit row whose changes reflect the diff."""
    client, headers = member
    project_id, req = _make_requirement(client, headers)
    url = f"/api/projects/{project_id}/requirements/{req['id']}"

    client.patch(url, json={"priority": "high"}, headers=headers)

    history = client.get(f"{url}/history", headers=headers)
    assert history.status_code == 200, history.text
    rows = history.json()
    updated = [r for r in rows if r["action"] == "updated"]
    assert len(updated) == 1
    entry = updated[0]
    assert entry["summary"] == f"Requisito {req['code']} atualizado"
    assert entry["changes"] == {"priority": {"old": "medium", "new": "high"}}


def test_noop_patch_records_no_history(member):
    """A PATCH that changes nothing adds no audit row (only the 'created' one remains)."""
    client, headers = member
    project_id, req = _make_requirement(client, headers)
    url = f"/api/projects/{project_id}/requirements/{req['id']}"

    # Re-send the existing title verbatim — nothing actually changes.
    response = client.patch(url, json={"title": req["title"]}, headers=headers)
    assert response.status_code == 200, response.text

    rows = client.get(f"{url}/history", headers=headers).json()
    assert [r["action"] for r in rows] == ["created"]


def test_patch_unknown_requirement_is_404(member):
    """PATCH on an id that isn't a requirement of this project → opaque 404."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    unknown = "00000000-0000-0000-0000-000000000000"

    response = client.patch(
        f"/api/projects/{project_id}/requirements/{unknown}",
        json={"title": "x"},
        headers=headers,
    )
    assert response.status_code == 404, response.text


def test_developer_and_client_cannot_patch(project_team):
    """Developers and clients are read-only on requirements → 403 on PATCH."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]

    created = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    req_id = created.json()["id"]
    url = f"/api/projects/{project_id}/requirements/{req_id}"

    for role in ("developer", "client"):
        headers = project_team["members"][role]["headers"]
        response = client.patch(url, json={"title": "Nope"}, headers=headers)
        assert response.status_code == 403, (role, response.text)
