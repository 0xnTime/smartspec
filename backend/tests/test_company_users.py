"""Company directory endpoint tests: GET /api/company/users (tenant-scoped)."""

from __future__ import annotations

from tests.conftest import auth_headers, register


def test_lists_company_roster_ordered_by_name(client):
    """The roster returns every user in the caller's company, ordered by name."""
    headers = auth_headers(
        register(client, name="Charlie", email="charlie@acme.com", company="Acme")
    )
    register(client, name="Alice", email="alice@acme.com", company="Acme")
    register(client, name="Bob", email="bob@acme.com", company="Acme")

    response = client.get("/api/company/users", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert [u["name"] for u in body] == ["Alice", "Bob", "Charlie"]
    # CompanyUserOut shape: id, name, email, and the free-text job title role.
    assert set(body[0]) == {"id", "name", "email", "role"}


def test_company_role_field_is_job_title_not_access_role(client):
    """The ``role`` field is the User's free-text job title, not a UserRole value."""
    headers = auth_headers(
        register(
            client,
            name="Ada",
            email="ada@acme.com",
            company="Acme",
            role="Lead Engineer",
        )
    )

    response = client.get("/api/company/users", headers=headers)
    assert response.status_code == 200, response.text
    [user] = response.json()
    assert user["role"] == "Lead Engineer"


def test_roster_never_leaks_other_companies(client):
    """Each caller sees only their own company's users — never another tenant's."""
    headers_a = auth_headers(
        register(client, name="Ann", email="ann@alpha.com", company="Alpha")
    )
    register(client, name="Amy", email="amy@alpha.com", company="Alpha")
    headers_b = auth_headers(
        register(client, name="Bea", email="bea@beta.com", company="Beta")
    )

    emails_a = {u["email"] for u in client.get("/api/company/users", headers=headers_a).json()}
    emails_b = {u["email"] for u in client.get("/api/company/users", headers=headers_b).json()}

    assert emails_a == {"ann@alpha.com", "amy@alpha.com"}
    assert emails_b == {"bea@beta.com"}


def test_requires_authentication(client):
    """Without a bearer token the roster is unauthorized."""
    response = client.get("/api/company/users")
    assert response.status_code == 401


def test_any_member_role_may_read_roster(project_team):
    """The endpoint is only tenant-scoped, so a non-admin (client) may read it too."""
    client = project_team["client"]
    headers = project_team["members"]["client"]["headers"]

    response = client.get("/api/company/users", headers=headers)
    assert response.status_code == 200, response.text
    # Admin + analyst + developer + client all in company "Acme".
    assert len(response.json()) == 4
