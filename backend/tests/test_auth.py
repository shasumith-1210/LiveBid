
from app.extensions import db
from app.models import User


def register_verified(client, payload):
    response = client.post("/api/auth/register", json=payload)


    with client.application.app_context():
        user = User.query.filter_by(email=payload["email"]).first()

        assert user is not None, "User was not created"

        user.is_verified = True
        db.session.commit()
        db.session.refresh(user)


        assert user.is_verified is True, "Verification update was not saved"

    return response


def test_register_success(client):
    response = client.post("/api/auth/register", json={
        "username": "newuser",
        "email": "newuser@example.com",
        "password": "TestPass123!",
        "full_name": "New User"
    })

    assert response.status_code == 201
    assert "Please check your email" in response.json["message"]

    with client.application.app_context():
        user = User.query.filter_by(email="newuser@example.com").first()
        assert user is not None
        assert user.is_verified is False


def test_unverified_user_cannot_login(client):
    client.post("/api/auth/register", json={
        "username": "unverified",
        "email": "unverified@example.com",
        "password": "TestPass123!",
        "full_name": "Unverified User"
    })

    response = client.post("/api/auth/login", json={
        "identifier": "unverified",
        "password": "TestPass123!"
    })

    assert response.status_code == 403
    assert response.json["code"] == "EMAIL_NOT_VERIFIED"


def test_register_duplicate_user(client):
    payload = {
        "username": "newuser",
        "email": "newuser@example.com",
        "password": "TestPass123!",
        "full_name": "New User"
    }

    client.post("/api/auth/register", json=payload)
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 409


def test_login_success(client):
    register_verified(client, {
        "username": "loginuser",
        "email": "login@example.com",
        "password": "TestPass123!",
        "full_name": "Login User"
    })

    # Check verification using a fresh database session.
    with client.application.app_context():
        db.session.remove()

        user = User.query.filter_by(
            email="login@example.com"
        ).first()


        assert user.is_verified is True

    response = client.post("/api/auth/login", json={
        "identifier": "loginuser",
        "password": "TestPass123!"
    })


    assert response.status_code == 200
    assert "access_token" in response.json


def test_login_invalid_password(client):
    client.post("/api/auth/register", json={
        "username": "loginuser",
        "email": "login@example.com",
        "password": "TestPass123!",
        "full_name": "Login User"
    })

    response = client.post("/api/auth/login", json={
        "identifier": "loginuser",
        "password": "WrongPassword123!"
    })

    assert response.status_code == 401


def test_current_user_without_token(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_current_user_with_token(client):
    register_verified(client, {
        "username": "meuser",
        "email": "me@example.com",
        "password": "TestPass123!",
        "full_name": "Me User"
    })

    login_response = client.post("/api/auth/login", json={
        "identifier": "meuser",
        "password": "TestPass123!"
    })

    token = login_response.json["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json["user"]["username"] == "meuser"


def test_profile_get_and_update(client):
    register_verified(client, {
        "username": "profileuser",
        "email": "profile@example.com",
        "password": "TestPass123!",
        "full_name": "Profile User"
    })

    login = client.post("/api/auth/login", json={
        "identifier": "profileuser",
        "password": "TestPass123!"
    })

    headers = {"Authorization": f"Bearer {login.json['access_token']}"}

    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json["user"]["created_at"] is not None

    response = client.patch("/api/auth/me", headers=headers, json={
        "full_name": "Updated User",
        "username": "updateduser"
    })

    assert response.status_code == 200
    assert response.json["user"]["full_name"] == "Updated User"
    assert response.json["user"]["username"] == "updateduser"


def test_profile_rejects_duplicate_email(client):
    for username, email in [
        ("profileone", "one@example.com"),
        ("profiletwo", "two@example.com")
    ]:
        register_verified(client, {
            "username": username,
            "email": email,
            "password": "TestPass123!",
            "full_name": username
        })

    login = client.post("/api/auth/login", json={
        "identifier": "profiletwo",
        "password": "TestPass123!"
    })

    headers = {"Authorization": f"Bearer {login.json['access_token']}"}

    response = client.patch("/api/auth/me", headers=headers, json={
        "email": "one@example.com"
    })

    assert response.status_code == 409


def test_change_password(client):
    from app.models import RefreshToken

    register_verified(client, {
        "username": "passworduser",
        "email": "password@example.com",
        "password": "TestPass123!",
        "full_name": "Password User"
    })

    # Create the original session.
    login = client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "TestPass123!"
    })
    assert login.status_code == 200

    old_access_token = login.json["access_token"]
    old_headers = {"Authorization": f"Bearer {old_access_token}"}

    with client.application.app_context():
        original_sessions = RefreshToken.query.all()
        assert original_sessions
        assert any(session.revoked_at is None for session in original_sessions)

    # Change the password.
    response = client.post("/api/auth/change-password", headers=old_headers, json={
        "current_password": "TestPass123!",
        "new_password": "NewPass123!"
    })
    assert response.status_code == 200

    # Existing access token must no longer work.
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401

    # Existing refresh session must also be revoked.
    with client.application.app_context():
        sessions = RefreshToken.query.all()
        assert sessions
        assert all(session.revoked_at is not None for session in sessions)

    # Old password must no longer work.
    assert client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "TestPass123!"
    }).status_code == 401

    # New password must work.
    assert client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "NewPass123!"
    }).status_code == 200

def test_changing_email_requires_verification_and_revokes_sessions(
    client, monkeypatch
):
    from urllib.parse import urlparse, parse_qs
    from app.models import User, EmailVerificationToken, RefreshToken

    sent = []

    monkeypatch.setattr(
        "app.auth.routes.send_verification_email",
        lambda recipient, url: sent.append((recipient, url)),
    )

    register_verified(client, {
        "username": "emailchange",
        "email": "before@example.com",
        "password": "TestPass123!",
        "full_name": "Email Change",
    })
    sent.clear()

    login = client.post("/api/auth/login", json={
        "identifier": "emailchange",
        "password": "TestPass123!",
    })
    assert login.status_code == 200

    access_token = login.json["access_token"]

    response = client.patch(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"email": "after@example.com"},
    )

    assert response.status_code == 200
    assert len(sent) == 1
    assert sent[0][0] == "after@example.com"

    with client.application.app_context():
        user = User.query.filter_by(
            email="after@example.com"
        ).first()

        assert user is not None
        assert user.is_verified is False

        sessions = RefreshToken.query.filter_by(
            user_id=user.id
        ).all()
        assert sessions
        assert all(session.revoked_at is not None for session in sessions)

        record = EmailVerificationToken.query.filter_by(
            user_id=user.id
        ).order_by(EmailVerificationToken.id.desc()).first()

        assert record is not None
        assert record.used_at is None

    unverified_login = client.post("/api/auth/login", json={
        "identifier": "after@example.com",
        "password": "TestPass123!",
    })
    assert unverified_login.status_code == 403

    token = parse_qs(urlparse(sent[0][1]).query)["token"][0]

    verification = client.post(
        "/api/auth/verify-email",
        json={"token": token},
    )
    assert verification.status_code == 200

    verified_login = client.post("/api/auth/login", json={
        "identifier": "after@example.com",
        "password": "TestPass123!",
    })
    assert verified_login.status_code == 200
