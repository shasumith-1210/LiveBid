
import hashlib
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, parse_qs

from app.extensions import db
from app.models import User, EmailVerificationToken


def register_user(client, monkeypatch):
    sent = []

    monkeypatch.setattr(
        "app.auth.routes.send_verification_email",
        lambda recipient, url: sent.append((recipient, url)),
    )

    response = client.post("/api/auth/register", json={
        "username": "verifyuser",
        "email": "verify@example.com",
        "password": "TestPass123!",
        "full_name": "Verify User",
    })

    assert response.status_code == 201
    assert len(sent) == 1

    token = parse_qs(urlparse(sent[0][1]).query)["token"][0]
    return token, sent


def test_verify_email_success_and_single_use(client, monkeypatch):
    token, _ = register_user(client, monkeypatch)

    response = client.post(
        "/api/auth/verify-email",
        json={"token": token},
    )
    assert response.status_code == 200

    with client.application.app_context():
        user = User.query.filter_by(
            email="verify@example.com"
        ).first()
        record = EmailVerificationToken.query.first()

        assert user.is_verified is True
        assert record.used_at is not None

    second = client.post(
        "/api/auth/verify-email",
        json={"token": token},
    )
    assert second.status_code == 400

    login = client.post("/api/auth/login", json={
        "identifier": "verifyuser",
        "password": "TestPass123!",
    })
    assert login.status_code == 200


def test_verify_email_rejects_expired_token(client, monkeypatch):
    token, _ = register_user(client, monkeypatch)

    with client.application.app_context():
        record = EmailVerificationToken.query.first()
        record.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        db.session.commit()

    response = client.post(
        "/api/auth/verify-email",
        json={"token": token},
    )

    assert response.status_code == 400

    with client.application.app_context():
        user = User.query.filter_by(
            email="verify@example.com"
        ).first()
        assert user.is_verified is False


def test_resend_verification_invalidates_previous_token(
    client, monkeypatch
):
    original_token, sent = register_user(client, monkeypatch)

    response = client.post(
        "/api/auth/resend-verification",
        json={"email": "verify@example.com"},
    )

    assert response.status_code == 200
    assert len(sent) == 2

    replacement_token = parse_qs(
        urlparse(sent[1][1]).query
    )["token"][0]

    assert replacement_token != original_token

    old_response = client.post(
        "/api/auth/verify-email",
        json={"token": original_token},
    )
    assert old_response.status_code == 400

    new_response = client.post(
        "/api/auth/verify-email",
        json={"token": replacement_token},
    )
    assert new_response.status_code == 200

    with client.application.app_context():
        user = User.query.filter_by(
            email="verify@example.com"
        ).first()
        assert user.is_verified is True


def test_resend_verification_unknown_email_is_generic(
    client, monkeypatch
):
    sent = []

    monkeypatch.setattr(
        "app.auth.routes.send_verification_email",
        lambda recipient, url: sent.append((recipient, url)),
    )

    response = client.post(
        "/api/auth/resend-verification",
        json={"email": "unknown@example.com"},
    )

    assert response.status_code == 200
    assert "If an unverified account exists" in response.json["message"]
    assert sent == []
