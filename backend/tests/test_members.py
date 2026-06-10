"""Member-management & role-enforcement tests (RF01 deepening).

Covers the §6 verification matrix: the per-role permission matrix on the
requirements write route and every member endpoint, the add-member flow, the
last-admin guard, tenant isolation, and ``my_role`` on ProjectOut.
"""

from __future__ import annotations

import pytest

from tests.conftest import (
    add_project_member,
    auth_headers,
    project_payload,
    register,
    requirement_payload,
    user_id_of,
)


# --- permission matrix -----------------------------------------------------


@pytest.mark.parametrize(
    ("role", "expected"),
    [("admin", 201), ("analyst", 201), ("developer", 403), ("client", 403)],
)
def test_create_requirement_role_matrix(project_team, role, expected):
    """POST .../requirements: admin & analyst may write; developer & client 403."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = (
        project_team["admin"]["headers"]
        if role == "admin"
        else project_team["members"][role]["headers"]
    )

    response = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=headers,
    )
    assert response.status_code == expected, response.text


@pytest.mark.parametrize("role", ["admin", "analyst", "developer", "client"])
def test_list_members_open_to_every_member(project_team, role):
    """GET .../members: any project member (all four roles) gets 200."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = (
        project_team["admin"]["headers"]
        if role == "admin"
        else project_team["members"][role]["headers"]
    )

    response = client.get(f"/api/projects/{project_id}/members", headers=headers)
    assert response.status_code == 200, response.text
    # admin + analyst + developer + client.
    assert len(response.json()) == 4


@pytest.mark.parametrize(
    ("role", "expected"),
    [("admin", 201), ("analyst", 403), ("developer", 403), ("client", 403)],
)
def test_add_member_role_matrix(project_team, role, expected):
    """POST .../members is admin-only; non-admin members get 403."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    company = project_team["company"]
    headers = (
        project_team["admin"]["headers"]
        if role == "admin"
        else project_team["members"][role]["headers"]
    )
    # A fresh same-company colleague to add (not yet on the project).
    newcomer_headers = auth_headers(
        register(client, name="Newcomer", email="newcomer@acme.com", company=company)
    )
    newcomer_id = user_id_of(client, newcomer_headers)

    response = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": newcomer_id, "role": "developer"},
        headers=headers,
    )
    assert response.status_code == expected, response.text


@pytest.mark.parametrize(
    ("role", "expected"),
    [("admin", 200), ("analyst", 403), ("developer", 403), ("client", 403)],
)
def test_change_role_matrix(project_team, role, expected):
    """PATCH .../members/{user_id} is admin-only; non-admins get 403."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = (
        project_team["admin"]["headers"]
        if role == "admin"
        else project_team["members"][role]["headers"]
    )
    # Always target the developer colleague (distinct from any non-admin caller
    # tested, and never the caller themselves for the admin case).
    target_id = project_team["members"]["developer"]["user_id"]

    response = client.patch(
        f"/api/projects/{project_id}/members/{target_id}",
        json={"role": "client"},
        headers=headers,
    )
    assert response.status_code == expected, response.text


@pytest.mark.parametrize(
    ("role", "expected"),
    [("admin", 204), ("analyst", 403), ("developer", 403), ("client", 403)],
)
def test_remove_member_matrix(project_team, role, expected):
    """DELETE .../members/{user_id} is admin-only; non-admins get 403."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    headers = (
        project_team["admin"]["headers"]
        if role == "admin"
        else project_team["members"][role]["headers"]
    )
    target_id = project_team["members"]["client"]["user_id"]

    response = client.delete(
        f"/api/projects/{project_id}/members/{target_id}", headers=headers
    )
    assert response.status_code == expected, response.text


# --- add member ------------------------------------------------------------


def test_admin_adds_colleague_then_appears_in_listing(project_team):
    """Admin adds a same-company colleague -> 201 and they show up in GET members."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    newcomer_headers = auth_headers(
        register(client, name="Newcomer", email="newcomer@acme.com", company="Acme")
    )
    newcomer_id = user_id_of(client, newcomer_headers)

    created = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": newcomer_id, "role": "developer"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body == {
        "user_id": newcomer_id,
        "name": "Newcomer",
        "email": "newcomer@acme.com",
        "role": "developer",
    }

    listing = client.get(
        f"/api/projects/{project_id}/members", headers=admin_headers
    ).json()
    assert newcomer_id in {m["user_id"] for m in listing}
    # The newcomer can now reach the project as a member.
    assert (
        client.get(f"/api/projects/{project_id}", headers=newcomer_headers).status_code
        == 200
    )


def test_add_user_from_another_company_is_404(project_team):
    """Adding a user that belongs to another company is an opaque 404."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    foreign_headers = auth_headers(
        register(client, name="Foreign", email="foreign@beta.com", company="Beta")
    )
    foreign_id = user_id_of(client, foreign_headers)

    response = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": foreign_id, "role": "analyst"},
        headers=admin_headers,
    )
    assert response.status_code == 404, response.text


def test_add_existing_member_is_409(project_team):
    """Re-adding a user already on the project conflicts with 409."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    existing_id = project_team["members"]["analyst"]["user_id"]

    response = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": existing_id, "role": "developer"},
        headers=admin_headers,
    )
    assert response.status_code == 409, response.text


def test_add_member_invalid_role_is_422(project_team):
    """An unknown access role is rejected by Pydantic with 422."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    newcomer_headers = auth_headers(
        register(client, name="Newcomer", email="newcomer@acme.com", company="Acme")
    )
    newcomer_id = user_id_of(client, newcomer_headers)

    response = client.post(
        f"/api/projects/{project_id}/members",
        json={"user_id": newcomer_id, "role": "superuser"},
        headers=admin_headers,
    )
    assert response.status_code == 422, response.text


# --- last-admin guard ------------------------------------------------------


def test_sole_admin_cannot_demote_self(project_team):
    """The sole admin demoting themselves is blocked with 409 (self-demotion)."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    admin_id = project_team["admin"]["user_id"]

    response = client.patch(
        f"/api/projects/{project_id}/members/{admin_id}",
        json={"role": "analyst"},
        headers=admin_headers,
    )
    assert response.status_code == 409, response.text


def test_sole_admin_cannot_remove_self(project_team):
    """The sole admin removing themselves is blocked with 409 (self-removal)."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    admin_id = project_team["admin"]["user_id"]

    response = client.delete(
        f"/api/projects/{project_id}/members/{admin_id}", headers=admin_headers
    )
    assert response.status_code == 409, response.text


def test_demote_admin_when_second_admin_exists_is_ok(project_team):
    """With two admins, demoting one back to a non-admin role succeeds (200)."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    # Promote the analyst colleague to a second admin.
    second_admin_id = project_team["members"]["analyst"]["user_id"]
    promote = client.patch(
        f"/api/projects/{project_id}/members/{second_admin_id}",
        json={"role": "admin"},
        headers=admin_headers,
    )
    assert promote.status_code == 200, promote.text

    # Now the original admin can demote the second admin — one admin remains.
    demote = client.patch(
        f"/api/projects/{project_id}/members/{second_admin_id}",
        json={"role": "developer"},
        headers=admin_headers,
    )
    assert demote.status_code == 200, demote.text
    assert demote.json()["role"] == "developer"


def test_remove_admin_when_second_admin_exists_is_ok(project_team):
    """With two admins, removing one succeeds (204) — one admin remains."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    second_admin_id = project_team["members"]["developer"]["user_id"]
    client.patch(
        f"/api/projects/{project_id}/members/{second_admin_id}",
        json={"role": "admin"},
        headers=admin_headers,
    )

    response = client.delete(
        f"/api/projects/{project_id}/members/{second_admin_id}", headers=admin_headers
    )
    assert response.status_code == 204, response.text


def test_second_admin_can_demote_the_other_admin(project_team):
    """A promoted admin may demote the original admin (not self) — leaves one admin."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    admin_id = project_team["admin"]["user_id"]
    second_admin_id = project_team["members"]["analyst"]["user_id"]
    second_admin_headers = project_team["members"]["analyst"]["headers"]
    client.patch(
        f"/api/projects/{project_id}/members/{second_admin_id}",
        json={"role": "admin"},
        headers=admin_headers,
    )

    # The second admin demotes the original admin — allowed because two admins exist.
    response = client.patch(
        f"/api/projects/{project_id}/members/{admin_id}",
        json={"role": "client"},
        headers=second_admin_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "client"


# --- change-role / remove not-found ----------------------------------------


def test_change_role_non_member_is_404(project_team):
    """Changing the role of a same-company user not on the project is 404."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    outsider_headers = auth_headers(
        register(client, name="Outsider", email="outsider@acme.com", company="Acme")
    )
    outsider_id = user_id_of(client, outsider_headers)

    response = client.patch(
        f"/api/projects/{project_id}/members/{outsider_id}",
        json={"role": "analyst"},
        headers=admin_headers,
    )
    assert response.status_code == 404, response.text


def test_remove_non_member_is_404(project_team):
    """Removing a same-company user not on the project is 404."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    admin_headers = project_team["admin"]["headers"]
    outsider_headers = auth_headers(
        register(client, name="Outsider", email="outsider@acme.com", company="Acme")
    )
    outsider_id = user_id_of(client, outsider_headers)

    response = client.delete(
        f"/api/projects/{project_id}/members/{outsider_id}", headers=admin_headers
    )
    assert response.status_code == 404, response.text


# --- tenant isolation ------------------------------------------------------


def test_non_member_same_company_gets_404_everywhere(project_team):
    """A same-company non-member is opaquely 404'd on every member endpoint."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    target_id = project_team["members"]["analyst"]["user_id"]
    outsider_headers = auth_headers(
        register(client, name="Outsider", email="outsider@acme.com", company="Acme")
    )
    outsider_id = user_id_of(client, outsider_headers)

    assert (
        client.get(f"/api/projects/{project_id}/members", headers=outsider_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/projects/{project_id}/members",
            json={"user_id": outsider_id, "role": "developer"},
            headers=outsider_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/projects/{project_id}/members/{target_id}",
            json={"role": "developer"},
            headers=outsider_headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/projects/{project_id}/members/{target_id}", headers=outsider_headers
        ).status_code
        == 404
    )


def test_foreign_company_user_gets_404_everywhere(project_team):
    """A user from another company is opaquely 404'd on every member endpoint."""
    client = project_team["client"]
    project_id = project_team["project_id"]
    target_id = project_team["members"]["analyst"]["user_id"]
    foreign_headers = auth_headers(
        register(client, name="Foreign", email="foreign@beta.com", company="Beta")
    )
    foreign_id = user_id_of(client, foreign_headers)

    assert (
        client.get(f"/api/projects/{project_id}/members", headers=foreign_headers).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/projects/{project_id}/members",
            json={"user_id": foreign_id, "role": "developer"},
            headers=foreign_headers,
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/projects/{project_id}/members/{target_id}",
            json={"role": "developer"},
            headers=foreign_headers,
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/projects/{project_id}/members/{target_id}", headers=foreign_headers
        ).status_code
        == 404
    )


# --- my_role on ProjectOut -------------------------------------------------


def test_creator_my_role_is_admin_on_all_project_responses(client):
    """The creator is admin on the create, list, and detail ProjectOut responses."""
    headers = auth_headers(register(client, email="owner@acme.com", company="Acme"))

    created = client.post("/api/projects", json=project_payload(), headers=headers)
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]
    assert created.json()["my_role"] == "admin"

    detail = client.get(f"/api/projects/{project_id}", headers=headers)
    assert detail.json()["my_role"] == "admin"

    listed = client.get("/api/projects", headers=headers).json()
    assert listed[0]["my_role"] == "admin"


def test_member_my_role_reflects_assigned_role(project_team):
    """An added member sees their assigned role as my_role on detail and list."""
    client = project_team["client"]
    project_id = project_team["project_id"]

    for role in ("analyst", "developer", "client"):
        headers = project_team["members"][role]["headers"]
        detail = client.get(f"/api/projects/{project_id}", headers=headers)
        assert detail.status_code == 200, detail.text
        assert detail.json()["my_role"] == role

        listed = client.get("/api/projects", headers=headers).json()
        assert [p["my_role"] for p in listed if p["id"] == project_id] == [role]
