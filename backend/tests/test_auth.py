def test_register_success(client):
    response = client.post("/api/auth/register", json={
        "username": "newuser",
        "email": "newuser@example.com",
        "password": "TestPass123!",
        "full_name": "New User"
    })

    assert response.status_code == 201
    assert response.json["message"] == "Registration successful"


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
    client.post("/api/auth/register", json={
        "username": "loginuser",
        "email": "login@example.com",
        "password": "TestPass123!",
        "full_name": "Login User"
    })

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
    client.post("/api/auth/register", json={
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
    client.post("/api/auth/register", json={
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
        client.post("/api/auth/register", json={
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
    client.post("/api/auth/register", json={
        "username": "passworduser",
        "email": "password@example.com",
        "password": "TestPass123!",
        "full_name": "Password User"
    })

    login = client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "TestPass123!"
    })

    headers = {"Authorization": f"Bearer {login.json['access_token']}"}

    response = client.post("/api/auth/change-password", headers=headers, json={
        "current_password": "TestPass123!",
        "new_password": "NewPass123!"
    })

    assert response.status_code == 200

    assert client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "TestPass123!"
    }).status_code == 401

    assert client.post("/api/auth/login", json={
        "identifier": "passworduser",
        "password": "NewPass123!"
    }).status_code == 200