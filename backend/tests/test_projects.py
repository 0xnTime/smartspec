"""Project charter endpoint tests (RF01): creation, listing, tenant isolation."""

from __future__ import annotations

from tests.conftest import auth_headers, project_payload, register, requirement_payload


def test_create_project_makes_creator_admin(member):
    """Creating a project returns the charter and grants the creator access."""
    client, headers = member

    created = client.post("/api/projects", json=project_payload(), headers=headers)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Onboarding revamp"
    assert body["manager"] == "Grace Hopper"
    assert body["sponsor"] == "Alan Turing"
    assert body["contact_email"] == "sponsor@example.com"
    assert body["problem"] == "Signup drop-off is too high."
    assert body["objective"] == "Reduce time-to-first-value."
    project_id = body["id"]

    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200
    assert [p["id"] for p in listed.json()] == [project_id]

    # The creator's admin membership is what makes the detail reachable.
    detail = client.get(f"/api/projects/{project_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == project_id


def test_list_returns_only_member_projects(client):
    """Each user sees only their own project, never the other tenant's."""
    headers_a = auth_headers(register(client, email="a@example.com", company="Alpha"))
    headers_b = auth_headers(register(client, email="b@example.com", company="Beta"))

    project_a = client.post(
        "/api/projects", json=project_payload(name="A project"), headers=headers_a
    ).json()["id"]
    project_b = client.post(
        "/api/projects", json=project_payload(name="B project"), headers=headers_b
    ).json()["id"]

    list_a = client.get("/api/projects", headers=headers_a).json()
    list_b = client.get("/api/projects", headers=headers_b).json()

    assert [p["id"] for p in list_a] == [project_a]
    assert [p["id"] for p in list_b] == [project_b]


def test_isolation_foreign_project_404(client):
    """A foreign-company project is an opaque 404 for detail and requirements."""
    headers_a = auth_headers(register(client, email="a@example.com", company="Alpha"))
    headers_b = auth_headers(register(client, email="b@example.com", company="Beta"))

    project_a = client.post(
        "/api/projects", json=project_payload(), headers=headers_a
    ).json()["id"]

    detail = client.get(f"/api/projects/{project_a}", headers=headers_b)
    assert detail.status_code == 404

    listed = client.get(f"/api/projects/{project_a}/requirements", headers=headers_b)
    assert listed.status_code == 404

    created = client.post(
        f"/api/projects/{project_a}/requirements",
        json=requirement_payload(),
        headers=headers_b,
    )
    assert created.status_code == 404


def test_date_order_validation(member):
    """expected_end_date before expected_start_date is rejected with 422."""
    client, headers = member
    response = client.post(
        "/api/projects",
        json=project_payload(
            expected_start_date="2026-06-01",
            expected_end_date="2026-05-01",
        ),
        headers=headers,
    )
    assert response.status_code == 422


def test_negative_money_422(member):
    """A negative financial figure is rejected with 422."""
    client, headers = member
    response = client.post(
        "/api/projects",
        json=project_payload(expected_savings=-1),
        headers=headers,
    )
    assert response.status_code == 422
