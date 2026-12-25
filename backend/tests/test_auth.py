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
