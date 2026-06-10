"""Attachment / evidence tests (RF07).

Covers the per-requirement evidence panel: any member may upload and list;
downloads come back as a redirect to a short-lived presigned URL; only the
uploader or a project admin may delete; tenant isolation and requirement scoping
give opaque 404s; oversized uploads are rejected; and each upload/delete lands in
the shared audit trail (RF03) under ``entity_type="attachment"``.

The storage layer is monkeypatched wholesale (``storage_calls`` fixture) so no
boto3 / MinIO is ever touched — the router is storage-agnostic by design, which
is exactly what makes this possible. Uses the ``project_team`` fixture (admin +
analyst/developer/client colleagues on one project) to drive the role matrix.
"""

from __future__ import annotations

import pytest

from tests.conftest import (
    auth_headers,
    project_payload,
    register,
    requirement_payload,
)


# --- storage stub ----------------------------------------------------------


@pytest.fixture
def storage_calls(monkeypatch):
    """Replace the boto3-backed storage functions with in-memory recorders.

    Returns a dict accumulating the calls so tests can assert the router put,
    presigned, and deleted the right keys without any network/S3 contact.
    """
    calls: dict[str, list] = {"put": [], "presigned": [], "deleted": []}

    def fake_put(key, fileobj, content_type):
        data = fileobj.read()
        calls["put"].append(
            {"key": key, "content_type": content_type, "size": len(data)}
        )

    def fake_presigned(key, expires=None):
        calls["presigned"].append({"key": key, "expires": expires})
        return f"https://minio.test/{key}?sig=test"

    def fake_delete(key):
        calls["deleted"].append(key)

    monkeypatch.setattr("app.storage.put_object", fake_put)
    monkeypatch.setattr("app.storage.presigned_get_url", fake_presigned)
    monkeypatch.setattr("app.storage.delete_object", fake_delete)
    return calls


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


def _attachments_url(project_id, requirement_id):
    return f"/api/projects/{project_id}/requirements/{requirement_id}/attachments"


def _upload(
    project_team,
    requirement_id,
    role,
    filename="evidence.png",
    content=b"fake-bytes",
    content_type="image/png",
):
    client = project_team["client"]
    project_id = project_team["project_id"]
    return client.post(
        _attachments_url(project_id, requirement_id),
        files={"file": (filename, content, content_type)},
        headers=_headers(project_team, role),
    )


# --- upload + list ---------------------------------------------------------


def test_member_can_upload_and_list(project_team, storage_calls):
    """Uploading streams to storage, persists metadata, and lists it back."""
    requirement_id = _create_requirement(project_team)
    client = project_team["client"]
    project_id = project_team["project_id"]

    resp = _upload(project_team, requirement_id, "analyst", filename="proof.pdf",
                   content=b"%PDF-1.4 ...", content_type="application/pdf")
    assert resp.status_code == 201, resp.text
    created = resp.json()
    assert created["filename"] == "proof.pdf"
    assert created["content_type"] == "application/pdf"
    assert created["size_bytes"] == len(b"%PDF-1.4 ...")
    assert created["uploaded_by_name"] == "Analyst"
    assert created["requirement_id"] == requirement_id
    # The bytes went to storage under a uuid-prefixed, requirement-scoped key.
    assert len(storage_calls["put"]) == 1
    key = storage_calls["put"][0]["key"]
    assert key.startswith(
        f"projects/{project_id}/requirements/{requirement_id}/"
    )
    assert key.endswith("-proof.pdf")
    # storage_key is internal — never leaked in the API view.
    assert "storage_key" not in created

    listing = client.get(
        _attachments_url(project_id, requirement_id),
        headers=_headers(project_team, "developer"),
    )
    assert listing.status_code == 200, listing.text
    names = [a["filename"] for a in listing.json()]
    assert names == ["proof.pdf"]


def test_developer_and_client_can_upload(project_team, storage_calls):
    """Evidence is open to every member, not just writers (mirrors comments)."""
    requirement_id = _create_requirement(project_team)
    for role in ("developer", "client"):
        resp = _upload(project_team, requirement_id, role)
        assert resp.status_code == 201, f"{role}: {resp.text}"


def test_empty_upload_rejected(project_team, storage_calls):
    """A zero-byte file is rejected (400) and nothing hits storage."""
    requirement_id = _create_requirement(project_team)
    resp = _upload(project_team, requirement_id, "admin", content=b"")
    assert resp.status_code == 400, resp.text
    assert storage_calls["put"] == []


def test_oversized_upload_rejected(project_team, storage_calls, monkeypatch):
    """A file past MAX_ATTACHMENT_BYTES is rejected (413), nothing stored."""
    monkeypatch.setattr("app.config.MAX_ATTACHMENT_BYTES", 8)
    requirement_id = _create_requirement(project_team)
    resp = _upload(project_team, requirement_id, "admin", content=b"123456789")
    assert resp.status_code == 413, resp.text
    assert storage_calls["put"] == []


def test_unsafe_filename_sanitized(project_team, storage_calls):
    """A path-traversal / unsafe filename is reduced to a safe basename."""
    requirement_id = _create_requirement(project_team)
    resp = _upload(
        project_team, requirement_id, "admin", filename="../../etc/pa ss wd.txt"
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["filename"] == "pa_ss_wd.txt"


# --- download --------------------------------------------------------------


def test_download_redirects_to_presigned_url(project_team, storage_calls):
    """GET /{id} 307-redirects to the presigned URL for the stored key."""
    requirement_id = _create_requirement(project_team)
    client = project_team["client"]
    project_id = project_team["project_id"]
    attachment_id = _upload(project_team, requirement_id, "admin").json()["id"]
    stored_key = storage_calls["put"][0]["key"]

    resp = client.get(
        f"{_attachments_url(project_id, requirement_id)}/{attachment_id}",
        headers=_headers(project_team, "client"),
        follow_redirects=False,
    )
    assert resp.status_code == 307, resp.text
    assert resp.headers["location"] == f"https://minio.test/{stored_key}?sig=test"
    assert storage_calls["presigned"][0]["key"] == stored_key


# --- delete + permissions --------------------------------------------------


def test_uploader_can_delete_own_attachment(project_team, storage_calls):
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    attachment_id = _upload(project_team, requirement_id, "analyst").json()["id"]
    stored_key = storage_calls["put"][0]["key"]

    resp = client.delete(
        f"{_attachments_url(project_id, requirement_id)}/{attachment_id}",
        headers=_headers(project_team, "analyst"),
    )
    assert resp.status_code == 204, resp.text
    # The object was purged from storage too.
    assert storage_calls["deleted"] == [stored_key]

    listing = client.get(
        _attachments_url(project_id, requirement_id),
        headers=_headers(project_team, "analyst"),
    )
    assert listing.json() == []


def test_admin_can_delete_others_attachment(project_team, storage_calls):
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    attachment_id = _upload(project_team, requirement_id, "developer").json()["id"]

    resp = client.delete(
        f"{_attachments_url(project_id, requirement_id)}/{attachment_id}",
        headers=_headers(project_team, "admin"),
    )
    assert resp.status_code == 204, resp.text
    assert len(storage_calls["deleted"]) == 1


def test_non_uploader_non_admin_cannot_delete(project_team, storage_calls):
    """A different non-admin member gets a 403, and nothing is deleted."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    attachment_id = _upload(project_team, requirement_id, "analyst").json()["id"]

    resp = client.delete(
        f"{_attachments_url(project_id, requirement_id)}/{attachment_id}",
        headers=_headers(project_team, "client"),
    )
    assert resp.status_code == 403, resp.text
    assert storage_calls["deleted"] == []


# --- isolation -------------------------------------------------------------


def test_attachments_hidden_from_non_member(project_team, storage_calls):
    """An outsider from another company gets the opaque 404, not the list."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    _upload(project_team, requirement_id, "admin")

    outsider = auth_headers(
        register(client, name="Mallory", email="mallory@evil.com", company="Evil")
    )
    resp = client.get(
        _attachments_url(project_id, requirement_id), headers=outsider
    )
    assert resp.status_code == 404


def test_attachment_requirement_scoped_to_project(member, storage_calls):
    """A requirement id from another project yields a 404, not a foreign upload."""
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
        _attachments_url(project_b, req["id"]),
        files={"file": ("x.txt", b"data", "text/plain")},
        headers=headers,
    )
    assert resp.status_code == 404, resp.text


def test_foreign_attachment_id_is_opaque_404(project_team, storage_calls):
    """An attachment id from a different requirement gives a 404, not a leak."""
    project_id = project_team["project_id"]
    client = project_team["client"]
    req_a = _create_requirement(project_team)
    req_b = _create_requirement(project_team)
    attachment_id = _upload(project_team, req_a, "admin").json()["id"]

    # Same project, wrong requirement → opaque 404.
    resp = client.get(
        f"{_attachments_url(project_id, req_b)}/{attachment_id}",
        headers=_headers(project_team, "admin"),
        follow_redirects=False,
    )
    assert resp.status_code == 404, resp.text


# --- audit trail (RF03 extension) ------------------------------------------


def test_attachment_upload_and_delete_recorded_in_history(
    project_team, storage_calls
):
    """Uploading and deleting each leave an 'attachment' entry in project history."""
    requirement_id = _create_requirement(project_team)
    project_id = project_team["project_id"]
    client = project_team["client"]
    admin_headers = _headers(project_team, "admin")

    attachment_id = _upload(project_team, requirement_id, "admin").json()["id"]

    history = client.get(
        f"/api/projects/{project_id}/history", headers=admin_headers
    ).json()
    entries = [e for e in history if e["entity_type"] == "attachment"]
    assert len(entries) == 1
    assert entries[0]["action"] == "created"
    assert entries[0]["entity_id"] == attachment_id

    client.delete(
        f"{_attachments_url(project_id, requirement_id)}/{attachment_id}",
        headers=admin_headers,
    )
    history = client.get(
        f"/api/projects/{project_id}/history", headers=admin_headers
    ).json()
    actions = sorted(
        e["action"] for e in history if e["entity_type"] == "attachment"
    )
    assert actions == ["created", "deleted"]
