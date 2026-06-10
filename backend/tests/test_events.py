"""Real-time polling tests (RNF03): cursor-based deltas over the audit log.

The /events feed reads the same ``audit_log`` rows the history view does, so
mutations are made through the real project API (create requirement / comment)
and asserted to surface as events. Reads are membership-guarded exactly like
/history, so a non-member gets the opaque 404.

Note on timing: ``audit_log.created_at`` is stamped by the database clock
(``func.now()`` → ``CURRENT_TIMESTAMP``), which under the SQLite test backend has
*second* granularity. The delta is ``created_at > since`` (strictly newer), so a
baseline cursor and a row created in the same wall-clock second would tie and be
excluded. The two delta tests therefore cross a one-second boundary after taking
the baseline, making the assertions deterministic regardless of clock precision
(on Postgres, sub-second ``now()`` makes the wait unnecessary but harmless).
"""

from __future__ import annotations

import time

from tests.conftest import (
    auth_headers,
    project_payload,
    register,
    requirement_payload,
)

# One second-boundary crossing: long enough that a row created afterwards has a
# strictly greater whole-second timestamp than a cursor taken before it.
_TICK = 1.1


def test_baseline_returns_no_events_with_cursor(member):
    """GET /events without ``since`` establishes a starting cursor, no history."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    resp = client.get(f"/api/projects/{project_id}/events", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["events"] == []
    assert body["cursor"]  # ISO datetime string present


def test_delta_returns_new_events_after_baseline(member):
    """A requirement then a comment created after baseline surface as events."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    baseline = client.get(
        f"/api/projects/{project_id}/events", headers=headers
    ).json()["cursor"]
    time.sleep(_TICK)

    req = client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=headers,
    )
    assert req.status_code == 201, req.text
    req_id = req.json()["id"]

    comment = client.post(
        f"/api/projects/{project_id}/requirements/{req_id}/comments",
        json={"body": "Looks good to me."},
        headers=headers,
    )
    assert comment.status_code == 201, comment.text

    resp = client.get(
        f"/api/projects/{project_id}/events",
        params={"since": baseline},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    entity_types = {e["entity_type"] for e in body["events"]}
    assert "requirement" in entity_types
    assert "comment" in entity_types
    # The cursor advanced strictly past the baseline.
    assert body["cursor"] > baseline


def test_polling_again_with_cursor_excludes_seen_events(member):
    """Re-polling with the returned cursor yields nothing and a stable cursor."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    baseline = client.get(
        f"/api/projects/{project_id}/events", headers=headers
    ).json()["cursor"]
    time.sleep(_TICK)

    client.post(
        f"/api/projects/{project_id}/requirements",
        json=requirement_payload(),
        headers=headers,
    )

    first = client.get(
        f"/api/projects/{project_id}/events",
        params={"since": baseline},
        headers=headers,
    ).json()
    assert len(first["events"]) == 1
    assert first["events"][0]["entity_type"] == "requirement"

    second = client.get(
        f"/api/projects/{project_id}/events",
        params={"since": first["cursor"]},
        headers=headers,
    ).json()
    assert second["events"] == []
    # No new rows → cursor is the echoed ``since``, i.e. stable.
    assert second["cursor"] == first["cursor"]


def test_events_hidden_from_non_member(member):
    """A user from another company gets the opaque 404, not the feed."""
    client, headers = member
    project_id = client.post(
        "/api/projects", json=project_payload(), headers=headers
    ).json()["id"]

    outsider = auth_headers(
        register(client, name="Mallory", email="mallory@evil.com", company="Evil")
    )
    resp = client.get(f"/api/projects/{project_id}/events", headers=outsider)
    assert resp.status_code == 404
