from urllib.parse import urlparse, parse_qs
from datetime import datetime, timedelta, timezone
import hashlib

from app.extensions import db
from app.models import User, PasswordResetToken, RefreshToken


def register_user(client, username="resetuser", email="reset@example.com"):
    response = client.post("/api/auth/register", json={
        "username": username,
        "email": email,
        "password": "TestPass123!",
        "full_name": "Reset User",
    })

    assert response.status_code == 201

    # Password-reset tests require an account that can log in.
    with client.application.app_context():
        user = User.query.filter_by(email=email).first()
        assert user is not None
        user.is_verified = True
        db.session.commit()

    return response


def request_reset(client, monkeypatch, email="reset@example.com"):
    sent = []
    monkeypatch.setattr(
        "app.auth.routes.send_password_reset_email",
        lambda recipient, url: sent.append((recipient, url)),
    )

    response = client.post(
        "/api/auth/forgot-password",
        json={"email": email},
    )
    return response, sent


def token_from_email(sent):
    assert len(sent) == 1
    return parse_qs(urlparse(sent[0][1]).query)["token"][0]


def test_forgot_password_sends_reset_link(client, monkeypatch):
    register_user(client)

    response, sent = request_reset(client, monkeypatch)

    assert response.status_code == 200
    assert "If an account exists" in response.json["message"]
    assert sent[0][0] == "reset@example.com"

    raw_token = token_from_email(sent)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    with client.application.app_context():
        record = PasswordResetToken.query.filter_by(
            token_hash=token_hash
        ).first()
        assert record is not None
        assert record.used_at is None


def test_forgot_password_unknown_email_has_generic_response(client, monkeypatch):
    response, sent = request_reset(
        client,
        monkeypatch,
        email="unknown@example.com",
    )

    assert response.status_code == 200
    assert "If an account exists" in response.json["message"]
    assert sent == []


def test_reset_password_success_and_revokes_sessions(client, monkeypatch):
    register_user(client)

    login = client.post("/api/auth/login", json={
        "identifier": "resetuser",
        "password": "TestPass123!",
    })
    assert login.status_code == 200
    old_access_token = login.json["access_token"]

    with client.application.app_context():
        original_sessions = RefreshToken.query.all()
        assert original_sessions
        assert any(session.revoked_at is None for session in original_sessions)

    _, sent = request_reset(client, monkeypatch)
    raw_token = token_from_email(sent)

    response = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "password": "NewPass123!",
    })

    assert response.status_code == 200

    with client.application.app_context():
        user = User.query.filter_by(email="reset@example.com").first()
        assert user.check_password("NewPass123!")

        reset_record = PasswordResetToken.query.first()
        assert reset_record.used_at is not None

        sessions = RefreshToken.query.filter_by(user_id=user.id).all()
        assert sessions
        assert all(session.revoked_at is not None for session in sessions)

    # The old password must no longer work.
    old_login = client.post("/api/auth/login", json={
        "identifier": "resetuser",
        "password": "TestPass123!",
    })
    assert old_login.status_code == 401

    # The new password must work.
    new_login = client.post("/api/auth/login", json={
        "identifier": "resetuser",
        "password": "NewPass123!",
    })
    assert new_login.status_code == 200

    # The access token issued before reset must be invalidated too.
    old_session_response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {old_access_token}"},
    )
    assert old_session_response.status_code == 401


def test_reset_password_rejects_expired_token(client, monkeypatch):
    register_user(client)
    _, sent = request_reset(client, monkeypatch)
    raw_token = token_from_email(sent)

    with client.application.app_context():
        record = PasswordResetToken.query.first()
        record.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    response = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "password": "NewPass123!",
    })

    assert response.status_code == 400
    assert "Invalid or expired" in response.json["error"]


def test_reset_password_token_can_only_be_used_once(client, monkeypatch):
    register_user(client)
    _, sent = request_reset(client, monkeypatch)
    raw_token = token_from_email(sent)

    first = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "password": "NewPass123!",
    })
    assert first.status_code == 200

    second = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "password": "AnotherPass123!",
    })
    assert second.status_code == 400


def test_reset_password_rejects_invalid_input(client):
    missing_token = client.post("/api/auth/reset-password", json={
        "password": "NewPass123!",
    })
    assert missing_token.status_code == 400

    short_password = client.post("/api/auth/reset-password", json={
        "token": "not-a-real-token",
        "password": "short",
    })
    assert short_password.status_code == 400

    invalid_token = client.post("/api/auth/reset-password", json={
        "token": "not-a-real-token",
        "password": "NewPass123!",
    })
    assert invalid_token.status_code == 400
