from datetime import datetime, timedelta, timezone
from app.extensions import db
from app.models import Auction, AuctionResult, User, Notification

def register_and_login(client, username, email):
    client.post("/api/auth/register", json={
        "username": username,
        "email": email,
        "password": "TestPass123!",
        "full_name": username.title(),
        "account_type": "seller"
    })

    # Normal test accounts should be verified before login.
    with client.application.app_context():
        user = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one()

        user.is_verified = True
        db.session.commit()

    response = client.post("/api/auth/login", json={
        "identifier": username,
        "password": "TestPass123!"
    })

    assert response.status_code == 200, response.get_json()

    token = response.json["access_token"]
    return {"Authorization": f"Bearer {token}"}

def auction_payload():
    now = datetime.now(timezone.utc)

    return {
        "title": "Test Gaming Laptop",
        "description": "A gaming laptop in excellent condition",
        "starting_price": "50000.00",
        "minimum_increment": "500.00",
        "start_time": (now + timedelta(hours=1)).isoformat(),
        "end_time": (now + timedelta(hours=3)).isoformat()
    }


def create_test_auction(client, headers):
    return client.post(
        "/api/auctions/",
        json=auction_payload(),
        headers=headers
    )


def test_create_auction_success(client):
    headers = register_and_login(
        client, "seller1", "seller1@example.com"
    )

    response = create_test_auction(client, headers)

    assert response.status_code == 201
    assert response.json["auction"]["title"] == "Test Gaming Laptop"
    assert response.json["auction"]["status"] == "upcoming"
    assert response.json["auction"]["highest_bid"] is None


def test_create_auction_without_token(client):
    response = client.post(
        "/api/auctions/",
        json=auction_payload()
    )

    assert response.status_code == 401


def test_create_auction_invalid_price(client):
    headers = register_and_login(
        client, "seller2", "seller2@example.com"
    )

    payload = auction_payload()
    payload["starting_price"] = "-100"

    response = client.post(
        "/api/auctions/",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400


def test_create_auction_invalid_time(client):
    headers = register_and_login(
        client, "seller3", "seller3@example.com"
    )

    payload = auction_payload()
    payload["start_time"] = "2020-01-01T10:00:00"

    response = client.post(
        "/api/auctions/",
        json=payload,
        headers=headers
    )

    assert response.status_code == 400


def test_list_auctions(client):
    headers = register_and_login(
        client, "seller4", "seller4@example.com"
    )

    create_test_auction(client, headers)

    response = client.get("/api/auctions/")

    assert response.status_code == 200
    assert len(response.json["auctions"]) == 1
    assert response.json["pagination"]["total_items"] == 1


def test_get_auction_details(client):
    headers = register_and_login(
        client, "seller5", "seller5@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    response = client.get(f"/api/auctions/{auction_id}")

    assert response.status_code == 200
    assert response.json["auction"]["title"] == "Test Gaming Laptop"
    assert response.json["auction"]["minimum_next_bid"] == "50000.00"


def test_get_nonexistent_auction(client):
    response = client.get("/api/auctions/9999")

    assert response.status_code == 404


def test_list_auctions_invalid_status(client):
    response = client.get("/api/auctions/?status=invalid")

    assert response.status_code == 400


def test_list_auctions_invalid_pagination(client):
    response = client.get("/api/auctions/?page=0")

    assert response.status_code == 400

def test_update_auction_success(client):
    headers = register_and_login(
        client, "update_seller", "update_seller@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    response = client.put(
        f"/api/auctions/{auction_id}",
        json={
            "title": "Updated Gaming Laptop",
            "description": "Updated description",
            "starting_price": "60000.00",
            "minimum_increment": "1000.00"
        },
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["auction"]["title"] == "Updated Gaming Laptop"


def test_update_auction_by_another_user(client):
    seller_headers = register_and_login(
        client, "owner", "owner@example.com"
    )
    other_headers = register_and_login(
        client, "other_user", "other@example.com"
    )

    create_response = create_test_auction(client, seller_headers)
    auction_id = create_response.json["auction"]["id"]

    response = client.put(
        f"/api/auctions/{auction_id}",
        json={"title": "Unauthorized Update"},
        headers=other_headers
    )

    assert response.status_code == 403


def test_cancel_auction_success(client):
    headers = register_and_login(
        client, "cancel_seller", "cancel_seller@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    response = client.delete(
        f"/api/auctions/{auction_id}",
        headers=headers
    )

    assert response.status_code == 200

    details = client.get(f"/api/auctions/{auction_id}")
    assert details.json["auction"]["status"] == "cancelled"


def test_cancel_already_cancelled_auction(client):
    headers = register_and_login(
        client, "cancel_again", "cancel_again@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    first_response = client.delete(
        f"/api/auctions/{auction_id}",
        headers=headers
    )
    assert first_response.status_code == 200

    second_response = client.delete(
        f"/api/auctions/{auction_id}",
        headers=headers
    )

    assert second_response.status_code == 400


def test_update_auction_with_bids(client):
    seller_headers = register_and_login(
        client, "bid_seller", "bid_seller@example.com"
    )

    create_response = create_test_auction(client, seller_headers)
    auction_id = create_response.json["auction"]["id"]

    # Make the auction active so a bid can be placed.
    from app.extensions import db
    from app.models import Auction

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        from datetime import datetime, timezone
        auction.status = "active"
        auction.start_time = datetime.now(timezone.utc)
        db.session.commit()

    bidder_headers = register_and_login(
        client, "bidder_test", "bidder_test@example.com"
    )

    bid_response = client.post(
        f"/api/auctions/{auction_id}/bids",
        json={"amount": "50000.00"},
        headers=bidder_headers
    )

    assert bid_response.status_code in (200, 201)

    update_response = client.put(
        f"/api/auctions/{auction_id}",
        json={"title": "Should Not Update"},
        headers=seller_headers
    )

    assert update_response.status_code == 400

def test_get_auction_result_before_completion(client):
    headers = register_and_login(
        client, "result_seller1", "result_seller1@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert response.status_code == 409


def test_get_auction_result_without_result_record(client):
    headers = register_and_login(
        client, "result_seller2", "result_seller2@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.status = "completed"
        db.session.commit()

    response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert response.status_code == 404


def test_get_auction_result_with_winner(client):
    seller_headers = register_and_login(
        client, "result_seller3", "result_seller3@example.com"
    )

    bidder_headers = register_and_login(
        client, "result_bidder3", "result_bidder3@example.com"
    )

    create_response = create_test_auction(client, seller_headers)
    auction_id = create_response.json["auction"]["id"]

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        auction.status = "completed"
        auction.highest_bid = 55000
        auction.highest_bidder_id = db.session.execute(
            db.select(User.id).where(
                User.username == "result_bidder3"
            )
        ).scalar_one()

        result = AuctionResult(
            auction_id=auction_id,
            winner_id=auction.highest_bidder_id,
            final_price=55000
        )

        db.session.add(result)
        db.session.commit()

    response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert response.status_code == 200
    assert response.json["winner"] is not None
    assert response.json["winner"]["username"] == "result_bidder3"
    assert float(response.json["final_price"]) == 55000.00


def test_get_auction_result_without_bids(client):
    headers = register_and_login(
        client, "result_seller4", "result_seller4@example.com"
    )

    create_response = create_test_auction(client, headers)
    auction_id = create_response.json["auction"]["id"]

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.status = "completed"

        result = AuctionResult(
            auction_id=auction_id,
            winner_id=None,
            final_price=None
        )

        db.session.add(result)
        db.session.commit()

    response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert response.status_code == 200
    assert response.json["winner"] is None
    assert response.json["final_price"] is None


def test_expired_auction_result_finalizes_and_notifies_once(client):
    seller_headers = register_and_login(
        client, "auto_result_seller", "auto_result_seller@example.com"
    )
    first_bidder_headers = register_and_login(
        client, "auto_result_bidder1", "auto_result_bidder1@example.com"
    )
    second_bidder_headers = register_and_login(
        client, "auto_result_bidder2", "auto_result_bidder2@example.com"
    )

    create_response = create_test_auction(client, seller_headers)
    assert create_response.status_code == 201
    auction_id = create_response.json["auction"]["id"]

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        now = datetime.now(timezone.utc)
        auction.status = "active"
        auction.start_time = now - timedelta(minutes=5)
        auction.end_time = now + timedelta(hours=1)
        db.session.commit()

    first_bid = client.post(
        f"/api/auctions/{auction_id}/bids",
        json={"amount": "50500.00"},
        headers=first_bidder_headers
    )
    assert first_bid.status_code in (200, 201), first_bid.get_json()

    second_bid = client.post(
        f"/api/auctions/{auction_id}/bids",
        json={"amount": "51500.00"},
        headers=second_bidder_headers
    )
    assert second_bid.status_code in (200, 201), second_bid.get_json()

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    result_response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert result_response.status_code == 200, result_response.get_json()
    assert result_response.json["status"] == "completed"
    assert result_response.json["winner"]["username"] == "auto_result_bidder2"
    assert float(result_response.json["final_price"]) == 51500.00

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        assert auction.status == "completed"

        notifications = db.session.execute(
            db.select(Notification).where(
                Notification.auction_id == auction_id
            )
        ).scalars().all()

        notification_types = {
            notification.user_id: notification.notification_type
            for notification in notifications
        }

        seller_id = auction.seller_id
        first_bidder_id = db.session.execute(
            db.select(User.id).where(
                User.username == "auto_result_bidder1"
            )
        ).scalar_one()
        second_bidder_id = db.session.execute(
            db.select(User.id).where(
                User.username == "auto_result_bidder2"
            )
        ).scalar_one()

        assert notification_types[seller_id] == "auction_ended"
        assert notification_types[first_bidder_id] == "auction_lost"
        assert notification_types[second_bidder_id] == "auction_won"
        assert len(notifications) == 6

    repeated_response = client.get(
        f"/api/auctions/{auction_id}/result"
    )
    assert repeated_response.status_code == 200

    with client.application.app_context():
        notifications_after_repeat = db.session.execute(
            db.select(Notification).where(
                Notification.auction_id == auction_id
            )
        ).scalars().all()

        results = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalars().all()

        assert len(notifications_after_repeat) == 6
        assert len(results) == 1


def test_expired_auction_result_finalizes_without_bids(client):
    seller_headers = register_and_login(
        client, "auto_empty_seller", "auto_empty_seller@example.com"
    )

    create_response = create_test_auction(client, seller_headers)
    assert create_response.status_code == 201
    auction_id = create_response.json["auction"]["id"]

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        now = datetime.now(timezone.utc)
        auction.status = "active"
        auction.start_time = now - timedelta(minutes=5)
        auction.end_time = now - timedelta(minutes=1)
        seller_id = auction.seller_id
        db.session.commit()

    response = client.get(
        f"/api/auctions/{auction_id}/result"
    )

    assert response.status_code == 200, response.get_json()
    assert response.json["status"] == "completed"
    assert response.json["winner"] is None
    assert response.json["final_price"] is None

    with client.application.app_context():
        auction_result = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalar_one()

        notifications = db.session.execute(
            db.select(Notification).where(
                Notification.auction_id == auction_id
            )
        ).scalars().all()

        assert auction_result.winner_id is None
        assert auction_result.final_price is None
        assert len(notifications) == 1
        assert notifications[0].user_id == seller_id
        assert notifications[0].notification_type == "auction_ended"
        assert "without any bids" in notifications[0].message
