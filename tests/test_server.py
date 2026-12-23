"""Unit and integration tests for the GigNado licensing and invitation server."""

from __future__ import annotations

import pathlib
import sqlite3
import time
from contextlib import closing

import app as server_app
import manage
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_licenses.sqlite3"
    monkeypatch.setattr(server_app, "DB", str(db_file))
    monkeypatch.delenv("GIGNADO_FEED_TOKEN", raising=False)
    return TestClient(server_app.app, raise_server_exceptions=False)


def test_health_and_security_headers(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "no-referrer"
    assert res.headers["cache-control"] == "no-store"


def test_license_lifecycle_issue_verify_and_revoke(client: TestClient) -> None:
    unknown_key = "x" * 48
    res = client.post("/v1/license/verify", json={"key": unknown_key})
    assert res.status_code == 200
    assert res.json() == {"active": False, "plan": "free", "expires": None}

    short_res = client.post("/v1/license/verify", json={"key": "too-short"})
    assert short_res.status_code == 422

    bad_char_res = client.post("/v1/license/verify", json={"key": ("a" * 32) + "\n"})
    assert bad_char_res.status_code == 422

    key, digest_hex = manage.issue_license(30)
    verify_res = client.post("/v1/license/verify", json={"key": key})
    assert verify_res.status_code == 200
    data = verify_res.json()
    assert data["active"] is True
    assert data["plan"] == "pro"
    assert data["expires"] > int(time.time())

    # Raw key must never be stored in SQLite; only its SHA-256 digest is persisted.
    with closing(sqlite3.connect(server_app.DB)) as db:
        rows = db.execute("SELECT digest FROM licenses").fetchall()
    assert rows == [(digest_hex,)]
    assert key not in str(rows)

    assert manage.revoke_license(digest_hex) is True
    revoked_res = client.post("/v1/license/verify", json={"key": key})
    assert revoked_res.status_code == 200
    assert revoked_res.json() == {"active": False, "plan": "free", "expires": None}


def test_manage_validation_errors(client: TestClient) -> None:
    with pytest.raises(ValueError):
        manage.issue_license(0)
    with pytest.raises(ValueError):
        manage.issue_license(400)
    with pytest.raises(ValueError):
        manage.revoke_license("not-a-sha256-digest")


def test_invitations_fail_closed_auth(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "provider": "prolific",
        "title": "Decision Study",
        "url": "https://app.prolific.com/studies/123",
        "amount": 12.5,
    }
    # Missing server token -> 401
    assert client.get("/v1/invitations").status_code == 401
    assert client.post("/v1/invitations", json=payload).status_code == 401

    # Weak server token (<32 chars) -> still fails closed with 401
    monkeypatch.setenv("GIGNADO_FEED_TOKEN", "short-token")
    res = client.get("/v1/invitations", headers={"Authorization": "Bearer short-token"})
    assert res.status_code == 401

    # Wrong Bearer token -> 401
    valid_token = "t" * 40
    monkeypatch.setenv("GIGNADO_FEED_TOKEN", valid_token)
    bad = client.get("/v1/invitations", headers={"Authorization": "Bearer " + ("x" * 40)})
    assert bad.status_code == 401
    assert bad.headers.get("www-authenticate") == "Bearer"


def test_invitations_ingest_validation_dedup_and_feed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = "test-feed-token-" + ("a" * 32)
    monkeypatch.setenv("GIGNADO_FEED_TOKEN", token)
    headers = {"Authorization": f"Bearer {token}"}

    bad_payloads = [
        {
            "provider": "prolific",
            "title": "HTTP link",
            "url": "http://app.prolific.com/studies/1",
            "amount": 10,
        },
        {
            "provider": "prolific",
            "title": "Credentialed link",
            "url": "https://user:pass@app.prolific.com/studies/1",
            "amount": 10,
        },
        {
            "provider": "prolific",
            "title": "Lookalike host",
            "url": "https://prolific.com.attacker.test/studies/1",
            "amount": 10,
        },
        {
            "provider": "prolific",
            "title": "Unexpected port",
            "url": "https://app.prolific.com:8443/studies/1",
            "amount": 10,
        },
    ]
    for bad in bad_payloads:
        res = client.post("/v1/invitations", json=bad, headers=headers)
        assert res.status_code == 400

    # Unknown provider or blank title rejected by Pydantic (422)
    assert (
        client.post(
            "/v1/invitations",
            json={
                "provider": "unknown",
                "title": "Study",
                "url": "https://prolific.com/studies/1",
                "amount": 10,
            },
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/v1/invitations",
            json={
                "provider": "prolific",
                "title": "   ",
                "url": "https://prolific.com/studies/1",
                "amount": 10,
            },
            headers=headers,
        ).status_code
        == 422
    )

    good = {
        "provider": "prolific",
        "title": "  UX Decision Study  ",
        "url": "https://app.prolific.com/studies/abc",
        "amount": 18.5,
        "minutes": 20,
    }
    r1 = client.post("/v1/invitations", json=good, headers=headers)
    r2 = client.post("/v1/invitations", json=good, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]

    feed_res = client.get("/v1/invitations", headers=headers)
    assert feed_res.status_code == 200
    items = feed_res.json()
    assert len(items) == 1
    assert items[0]["title"] == "UX Decision Study"
    assert items[0]["amount"] == 18.5
    assert items[0]["minutes"] == 20
    assert items[0]["provider"] == "prolific"
