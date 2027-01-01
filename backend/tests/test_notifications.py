from app.extensions import db
from app.models import Notification, User


def register_and_login(client, username, email):
    client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "TestPass123!",
            "full_name": username.title(),
            "account_type": "seller"
        }
    )

    # Verify normal test accounts before login.
    with client.application.app_context():
        user = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one()

        user.is_verified = True
        db.session.commit()

    response = client.post(
        "/api/auth/login",
        json={
            "identifier": username,
            "password": "TestPass123!"
        }
    )

    assert response.status_code == 200, response.get_json()

    token = response.json["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_test_notification(user_id, message="You have been outbid!"):
    notification = Notification(
        user_id=user_id,
        auction_id=None,
        bid_id=None,
        notification_type="outbid",
        message=message
    )

    db.session.add(notification)
    db.session.flush()

    notification_id = notification.id

    db.session.commit()

    return notification_id

def test_get_notifications_success(client):
    headers = register_and_login(
        client, "notification_user1", "notification1@example.com"
    )

    with client.application.app_context():
        from app.models import User

        user = db.session.execute(
            db.select(User).where(User.username == "notification_user1")
        ).scalar_one()

        create_test_notification(user.id)

    response = client.get(
        "/api/notifications/",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["total_notifications"] == 1
    assert len(response.json["notifications"]) == 1
    assert response.json["notifications"][0]["message"] == "You have been outbid!"
    assert response.json["notifications"][0]["is_read"] is False


def test_mark_notification_as_read(client):
    headers = register_and_login(
        client, "notification_user2", "notification2@example.com"
    )

    with client.application.app_context():
        from app.models import User

        user = db.session.execute(
            db.select(User).where(User.username == "notification_user2")
        ).scalar_one()

        notification_id = create_test_notification(user.id)

    response = client.patch(
        f"/api/notifications/{notification_id}/read",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["notification_id"] == notification_id
    assert response.json["is_read"] is True


def test_user_cannot_mark_another_users_notification_as_read(client):
    owner_headers = register_and_login(
        client, "notification_owner", "notification_owner@example.com"
    )

    other_headers = register_and_login(
        client, "notification_other", "notification_other@example.com"
    )

    with client.application.app_context():
        from app.models import User

        owner = db.session.execute(
            db.select(User).where(User.username == "notification_owner")
        ).scalar_one()

        notification_id = create_test_notification(owner.id)

    response = client.patch(
        f"/api/notifications/{notification_id}/read",
        headers=other_headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Notification not found"


def test_nonexistent_notification_returns_404(client):
    headers = register_and_login(
        client, "notification_user3", "notification3@example.com"
    )

    response = client.patch(
        "/api/notifications/9999/read",
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "Notification not found"


def test_get_notifications_without_token(client):
    response = client.get("/api/notifications/")

    assert response.status_code == 401


def test_mark_all_notifications_as_read(client):
    headers = register_and_login(
        client, "notification_read_all", "notification_read_all@example.com"
    )

    with client.application.app_context():
        from app.models import User

        user = db.session.execute(
            db.select(User).where(User.username == "notification_read_all")
        ).scalar_one()

        create_test_notification(user.id, "First notification")
        create_test_notification(user.id, "Second notification")

    response = client.post(
        "/api/notifications/read-all",
        headers=headers
    )

    assert response.status_code == 200

    notifications = client.get(
        "/api/notifications/",
        headers=headers
    ).json["notifications"]

    assert len(notifications) == 2
    assert all(n["is_read"] is True for n in notifications)
