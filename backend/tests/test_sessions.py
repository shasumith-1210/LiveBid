import threading
from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import RefreshToken, User

PUBLIC = {
    ("GET", "/health"),
    ("GET", "/health/db"),
    ("POST", "/api/auth/register"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/forgot-password"),
    ("POST", "/api/auth/reset-password"),
    ("GET", "/api/auth/csrf"),
    ("POST", "/api/auth/refresh"),
    ("POST", "/api/auth/logout"),
    ("GET", "/api/auctions/"),
    ("GET", "/api/auctions/1"),
    ("GET", "/api/auctions/1/result"),
    ("GET", "/api/auctions/1/bids"),
    ("GET", "/api/uploads/1"),
    ("POST", "/api/auth/verify-email"),
    ("POST", "/api/auth/resend-verification"),
}

def login(client, role="buyer"):
    client.post("/api/auth/register", json=dict(
        username="sam",
        email="s@x.com",
        password="password123",
        full_name="Sam",
        account_type=role
    ))

    with client.application.app_context():
        user = User.query.filter_by(username="sam").first()
        user.is_verified = True
        db.session.commit()

    return client.post("/api/auth/login", json=dict(
        identifier="sam",
        password="password123"
    ))


def bearer(response):
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}


def csrf(client):
    return {"X-CSRF-Token": client.get("/api/auth/csrf").get_json()["csrf_token"] or ""}


def cookie(client, name):
    return client.get_cookie(name, path="/api/auth").value


def replay(client, token, token_csrf):
    client.set_cookie("livebid_refresh", token, path="/api/auth")
    client.set_cookie("livebid_csrf", token_csrf, path="/api/auth")
    return client.post("/api/auth/refresh", headers={"X-CSRF-Token": token_csrf})


def test_rotation_then_race_then_reuse(client, app):
    assert all("HttpOnly" in c for c in login(client).headers.getlist("Set-Cookie"))
    old = cookie(client, "livebid_refresh"), cookie(client, "livebid_csrf")
    assert client.post("/api/auth/refresh", headers=csrf(client)).status_code == 200
    new = cookie(client, "livebid_refresh"), cookie(client, "livebid_csrf")
    assert replay(client, *old).status_code == 409          # within grace: session survives
    assert replay(client, *new).status_code == 200
    app.config["REFRESH_REUSE_GRACE_SECONDS"] = 0
    newest = cookie(client, "livebid_refresh"), cookie(client, "livebid_csrf")
    assert replay(client, *old).status_code == 401          # real reuse: family revoked
    assert replay(client, *newest).status_code == 401


def test_logout_revokes_refresh_and_access(client):
    headers = bearer(login(client))
    saved = cookie(client, "livebid_refresh"), cookie(client, "livebid_csrf")
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    assert client.post("/api/auth/logout", headers=csrf(client)).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    assert replay(client, *saved).status_code == 401


def test_invalid_csrf_and_failed_refresh(client):
    assert client.post("/api/auth/refresh").status_code == 401
    headers = bearer(login(client))
    for bad in ({}, {"X-CSRF-Token": "wrong"}):
        assert client.post("/api/auth/refresh", headers=bad).status_code == 403
        assert client.post("/api/auth/logout", headers=bad).status_code == 403
    assert client.get("/api/auth/me", headers=headers).status_code == 200


def test_expired_refresh(client):
    login(client)
    RefreshToken.query.first().expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.session.commit()
    assert client.post("/api/auth/refresh", headers=csrf(client)).status_code == 401


def test_inactive_user_rejected_everywhere(client, app):
    headers = bearer(login(client, "seller"))
    token_csrf = csrf(client)
    User.query.first().is_active = False
    db.session.commit()
    checked = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        path = (
            rule.rule
            .replace("<int:auction_id>", "1")
            .replace("<int:notification_id>", "1")
            .replace("<int:user_id>", "1")
            .replace("<key>", "1")
        )
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            if (method, path) not in PUBLIC:
                assert client.open(path, method=method, json={}, headers=headers).status_code == 401, (method, path)
                checked.append((method, path))
    assert len(checked) >= 7
    assert client.post("/api/auth/refresh", headers=token_csrf).status_code == 401
    assert client.post("/api/auth/login", json=dict(identifier="sam", password="password123")).status_code == 403


def test_buyer_cannot_use_seller_endpoints(client):
    headers = bearer(login(client, "buyer"))
    for method, path in (("POST", "/api/auctions/"), ("PUT", "/api/auctions/1"), ("DELETE", "/api/auctions/1")):
        assert client.open(path, method=method, json={}, headers=headers).status_code == 403


def test_admin_cannot_self_register(client):
    body = dict(username="eve", email="e@x.com", password="password123", full_name="Eve", account_type="admin")
    assert client.post("/api/auth/register", json=body).status_code == 400


def test_bad_types(client):
    assert client.post("/api/auth/login", json={"identifier": 1}).status_code == 400
    assert client.post("/api/auth/register", json=[1]).status_code == 400


def test_production_cors_preflight(client):
    origin = "http://localhost:5173"
    asked = {"Origin": origin, "Access-Control-Request-Method": "POST",
             "Access-Control-Request-Headers": "content-type,x-csrf-token,authorization"}
    allowed = client.options("/api/auth/refresh", headers=asked).headers
    assert allowed["Access-Control-Allow-Origin"] == origin
    assert allowed["Access-Control-Allow-Credentials"] == "true"
    assert "x-csrf-token" in allowed["Access-Control-Allow-Headers"].lower()
    asked["Origin"] = "https://evil.example"
    assert "Access-Control-Allow-Origin" not in client.options("/api/auth/refresh", headers=asked).headers


def test_concurrent_refresh(client, app):
    if db.engine.dialect.name != "postgresql":
        pytest.skip("needs PostgreSQL row locks")
    login(client)
    token, token_csrf = cookie(client, "livebid_refresh"), cookie(client, "livebid_csrf")
    results, gate = [], threading.Barrier(5)

    def attempt():
        other = app.test_client()
        gate.wait()
        results.append(replay(other, token, token_csrf).status_code)

    threads = [threading.Thread(target=attempt) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [200, 409, 409, 409, 409]
    db.session.rollback()
    assert RefreshToken.query.filter_by(revoked_at=None).count() == 1
