from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from flask_jwt_extended import create_access_token

from app.extensions import db
from app.models import User, RefreshToken


def make_user(client, role="buyer", username=None):
    username = username or f"user_{uuid4().hex[:10]}"

    with client.application.app_context():
        user = User(
            username=username,
            email=f"{username}@example.com",
            full_name=username,
            password_hash="test-password-hash",
            role=role,
            is_verified=True,
            is_active=True,
        )
        db.session.add(user)
        db.session.flush()

        family = str(uuid4())
        db.session.add(RefreshToken(
            user_id=user.id,
            family=family,
            token_hash=uuid4().hex + uuid4().hex,
            csrf_hash=uuid4().hex,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        ))

        token = create_access_token(
            identity=str(user.id),
            additional_claims={"sid": family},
        )
        user_id = user.id
        db.session.commit()

        return user_id, {"Authorization": f"Bearer {token}"}


def test_admin_endpoints_require_authentication(client):
    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/users").status_code == 401


@pytest.mark.parametrize("role", ["buyer", "seller"])
def test_non_admin_cannot_access_admin_endpoints(client, role):
    _, headers = make_user(client, role=role)

    assert client.get("/api/admin/overview", headers=headers).status_code == 403
    assert client.get("/api/admin/users", headers=headers).status_code == 403


def test_admin_can_view_overview_and_users(client):
    _, admin_headers = make_user(client, role="admin")
    make_user(client, role="buyer", username="listedbuyer")

    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json["total_users"] == 2
    assert "total_auctions" in overview.json
    assert "total_bids" in overview.json
    assert "active_auctions" in overview.json

    response = client.get("/api/admin/users?page=1&per_page=20", headers=admin_headers)
    assert response.status_code == 200
    assert response.json["pagination"]["total"] == 2

    listed = next(
        user for user in response.json["users"]
        if user["username"] == "listedbuyer"
    )
    assert listed["role"] == "buyer"
    assert listed["is_active"] is True
    assert "password_hash" not in listed
    assert "email" not in listed


def test_admin_rejects_invalid_status_payload(client):
    _, admin_headers = make_user(client, role="admin")
    target_id, _ = make_user(client, role="buyer")

    response = client.patch(
        f"/api/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": "false"},
    )
    assert response.status_code == 400


def test_admin_cannot_suspend_own_account(client):
    admin_id, admin_headers = make_user(client, role="admin")

    response = client.patch(
        f"/api/admin/users/{admin_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 400


def test_admin_cannot_suspend_another_admin(client):
    _, admin_headers = make_user(client, role="admin")
    other_admin_id, _ = make_user(client, role="admin")

    response = client.patch(
        f"/api/admin/users/{other_admin_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 403


def test_suspending_user_revokes_existing_access_session(client):
    _, admin_headers = make_user(client, role="admin")
    target_id, target_headers = make_user(client, role="buyer")

    response = client.patch(
        f"/api/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 200
    assert response.json["user"]["is_active"] is False

    # The target's previously issued access token must now be rejected.
    response = client.get("/api/auth/me", headers=target_headers)
    assert response.status_code == 401

    with client.application.app_context():
        target = db.session.get(User, target_id)
        assert target.is_active is False

        active_sessions = RefreshToken.query.filter_by(
            user_id=target_id,
            revoked_at=None,
        ).count()
        assert active_sessions == 0


def test_admin_can_restore_suspended_user(client):
    _, admin_headers = make_user(client, role="admin")
    target_id, _ = make_user(client, role="buyer")

    response = client.patch(
        f"/api/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 200

    response = client.patch(
        f"/api/admin/users/{target_id}/status",
        headers=admin_headers,
        json={"is_active": True},
    )
    assert response.status_code == 200
    assert response.json["user"]["is_active"] is True


def test_admin_user_not_found(client):
    _, admin_headers = make_user(client, role="admin")

    response = client.patch(
        "/api/admin/users/999999/status",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert response.status_code == 404
