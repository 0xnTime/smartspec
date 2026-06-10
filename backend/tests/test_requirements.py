"""Standardized requirement endpoint tests (RF02): code numbering and defaults."""

from __future__ import annotations

from tests.conftest import project_payload, requirement_payload


def test_requirement_code_numbering(member):
    """Codes increment per type: RF01, RF02 for functional; RNF01 independently."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]
    url = f"/api/projects/{project_id}/requirements"

    first = client.post(url, json=requirement_payload(type="functional"), headers=headers)
    second = client.post(url, json=requirement_payload(type="functional"), headers=headers)
    non_functional = client.post(
        url, json=requirement_payload(type="non_functional"), headers=headers
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert non_functional.status_code == 201, non_functional.text

    assert first.json()["code"] == "RF01"
    assert second.json()["code"] == "RF02"
    # The non_functional sequence is independent of the functional one.
    assert non_functional.json()["code"] == "RNF01"


def test_requirement_defaults(member):
    """A new requirement defaults to status=draft and author_id=caller."""
    client, headers = member
    me = client.get("/api/me", headers=headers).json()

    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    created = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "draft"
    assert body["author_id"] == me["id"]
