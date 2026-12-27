from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import Auction, User


def register_and_login(client, username, email):
    register_response = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "email": email,
            "password": "TestPass123!",
            "full_name": username.title(),
            "account_type": "seller"
        }
    )
    assert register_response.status_code == 201

    # Verify the account for tests that need a logged-in user.
    with client.application.app_context():
        user = User.query.filter_by(username=username).first()
        assert user is not None
        user.is_verified = True
        db.session.commit()

    login_response = client.post(
        "/api/auth/login",
        json={
            "identifier": username,
            "password": "TestPass123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_active_auction(client, seller_headers):
    now = datetime.now(timezone.utc)

    response = client.post(
        "/api/auctions/",
        json={
            "title": "Test Bidding Laptop",
            "description": "Auction for bidding tests",
            "starting_price": "1000.00",
            "minimum_increment": "100.00",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=3)).isoformat()
        },
        headers=seller_headers
    )

    assert response.status_code == 201
    auction_id = response.json["auction"]["id"]

    # Activate the auction for testing.
    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.status = "active"
        auction.start_time = now - timedelta(minutes=5)
        auction.end_time = now + timedelta(hours=1)
        db.session.commit()

    return auction_id


def place_bid(client, auction_id, headers, amount):
    return client.post(
        f"/api/auctions/{auction_id}/bids",
        json={"amount": amount},
        headers=headers
    )


def test_first_bid_success(client):
    seller_headers = register_and_login(
        client, "bid_seller1", "bid_seller1@example.com"
    )
    bidder_headers = register_and_login(
        client, "bidder1", "bidder1@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    response = place_bid(
        client, auction_id, bidder_headers, "1000.00"
    )

    assert response.status_code in (200, 201)


def test_higher_subsequent_bid_success(client):
    seller_headers = register_and_login(
        client, "bid_seller2", "bid_seller2@example.com"
    )
    bidder1_headers = register_and_login(
        client, "bidder2", "bidder2@example.com"
    )
    bidder2_headers = register_and_login(
        client, "bidder3", "bidder3@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    first_bid = place_bid(
        client, auction_id, bidder1_headers, "1000.00"
    )
    assert first_bid.status_code in (200, 201)

    second_bid = place_bid(
        client, auction_id, bidder2_headers, "1100.00"
    )

    assert second_bid.status_code in (200, 201)


def test_lower_bid_rejected(client):
    seller_headers = register_and_login(
        client, "bid_seller3", "bid_seller3@example.com"
    )
    bidder1_headers = register_and_login(
        client, "bidder4", "bidder4@example.com"
    )
    bidder2_headers = register_and_login(
        client, "bidder5", "bidder5@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    first_bid = place_bid(
        client, auction_id, bidder1_headers, "1200.00"
    )
    assert first_bid.status_code in (200, 201)

    lower_bid = place_bid(
        client, auction_id, bidder2_headers, "1100.00"
    )

    assert lower_bid.status_code == 400


def test_seller_cannot_bid_on_own_auction(client):
    seller_headers = register_and_login(
        client, "bid_seller4", "bid_seller4@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    response = place_bid(
        client, auction_id, seller_headers, "1000.00"
    )

    assert response.status_code == 400
    assert response.json["error"] == "Sellers cannot bid on their own auctions"


def test_bid_before_auction_starts_rejected(client):
    seller_headers = register_and_login(
        client, "bid_seller5", "bid_seller5@example.com"
    )
    bidder_headers = register_and_login(
        client, "bidder6", "bidder6@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.start_time = datetime.now(timezone.utc) + timedelta(hours=1)
        db.session.commit()

    response = place_bid(
        client, auction_id, bidder_headers, "1000.00"
    )

    assert response.status_code == 400


def test_bid_after_auction_ends_rejected(client):
    seller_headers = register_and_login(
        client, "bid_seller6", "bid_seller6@example.com"
    )
    bidder_headers = register_and_login(
        client, "bidder7", "bidder7@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.session.commit()

    response = place_bid(
        client, auction_id, bidder_headers, "1000.00"
    )

    assert response.status_code == 400


def test_invalid_bid_amount_rejected(client):
    seller_headers = register_and_login(
        client, "bid_seller7", "bid_seller7@example.com"
    )
    bidder_headers = register_and_login(
        client, "bidder8", "bidder8@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    response = place_bid(
        client, auction_id, bidder_headers, "-500"
    )

    assert response.status_code == 400


def test_unverified_bidder_cannot_place_bid(client):
    seller_headers = register_and_login(
        client, "bid_seller8", "bid_seller8@example.com"
    )
    bidder_headers = register_and_login(
        client, "bidder_unverified", "bidder_unverified@example.com"
    )

    auction_id = create_active_auction(client, seller_headers)

    # Revoke verification after login to test the bidding restriction.
    with client.application.app_context():
        bidder = User.query.filter_by(
            username="bidder_unverified"
        ).first()
        assert bidder is not None
        bidder.is_verified = False
        db.session.commit()
        db.session.expire_all()

    response = place_bid(
        client, auction_id, bidder_headers, "1000.00"
    )

    assert response.status_code == 403
    assert response.json["code"] == "EMAIL_NOT_VERIFIED"


def test_anti_sniping_extends_auction_by_two_minutes(client):
    seller = register_and_login(
        client, "anti_seller1", "anti_seller1@example.com"
    )
    bidder = register_and_login(
        client, "anti_bidder1", "anti_bidder1@example.com"
    )
    auction_id = create_active_auction(client, seller)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) + timedelta(seconds=20)
        db.session.commit()
        db.session.refresh(auction)
        original_end = auction.end_time

    response = place_bid(client, auction_id, bidder, "1000.00")

    assert response.status_code == 201
    result = response.json["bid"]
    assert result["auction_extended"] is True
    assert result["extension_seconds"] == 120
    assert result["total_extension_seconds"] == 120

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        db.session.refresh(auction)
        assert abs(
            (auction.end_time - original_end).total_seconds() - 120
        ) < 1
        assert auction.total_extension_seconds == 120


def test_anti_sniping_does_not_extend_outside_trigger_window(client):
    seller = register_and_login(
        client, "anti_seller2", "anti_seller2@example.com"
    )
    bidder = register_and_login(
        client, "anti_bidder2", "anti_bidder2@example.com"
    )
    auction_id = create_active_auction(client, seller)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) + timedelta(minutes=5)
        db.session.commit()

    response = place_bid(client, auction_id, bidder, "1000.00")

    assert response.status_code == 201
    result = response.json["bid"]
    assert result["auction_extended"] is False
    assert result["extension_seconds"] == 0
    assert result["total_extension_seconds"] == 0

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        assert auction.total_extension_seconds == 0


def test_anti_sniping_respects_remaining_extension_cap(client):
    seller = register_and_login(
        client, "anti_seller3", "anti_seller3@example.com"
    )
    bidder = register_and_login(
        client, "anti_bidder3", "anti_bidder3@example.com"
    )
    auction_id = create_active_auction(client, seller)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) + timedelta(seconds=20)
        auction.total_extension_seconds = 540
        db.session.commit()
        db.session.refresh(auction)
        original_end = auction.end_time

    response = place_bid(client, auction_id, bidder, "1000.00")

    assert response.status_code == 201
    result = response.json["bid"]
    assert result["auction_extended"] is True
    assert result["extension_seconds"] == 60
    assert result["total_extension_seconds"] == 600

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        db.session.refresh(auction)
        assert abs(
            (auction.end_time - original_end).total_seconds() - 60
        ) < 1
        assert auction.total_extension_seconds == 600


def test_anti_sniping_does_not_extend_after_cap_is_reached(client):
    seller = register_and_login(
        client, "anti_seller4", "anti_seller4@example.com"
    )
    bidder = register_and_login(
        client, "anti_bidder4", "anti_bidder4@example.com"
    )
    auction_id = create_active_auction(client, seller)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) + timedelta(seconds=20)
        auction.total_extension_seconds = 600
        db.session.commit()

    response = place_bid(client, auction_id, bidder, "1000.00")

    assert response.status_code == 201
    result = response.json["bid"]
    assert result["auction_extended"] is False
    assert result["extension_seconds"] == 0
    assert result["total_extension_seconds"] == 600

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        assert auction.total_extension_seconds == 600


def test_rejected_bid_does_not_extend_auction(client):
    seller = register_and_login(
        client, "anti_seller5", "anti_seller5@example.com"
    )
    first_bidder = register_and_login(
        client, "anti_bidder5", "anti_bidder5@example.com"
    )
    second_bidder = register_and_login(
        client, "anti_bidder6", "anti_bidder6@example.com"
    )
    auction_id = create_active_auction(client, seller)

    first_response = place_bid(
        client, auction_id, first_bidder, "1200.00"
    )
    assert first_response.status_code == 201

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) + timedelta(seconds=20)
        db.session.commit()
        db.session.refresh(auction)
        original_end = auction.end_time

    rejected_response = place_bid(
        client, auction_id, second_bidder, "1100.00"
    )

    assert rejected_response.status_code == 400

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        db.session.refresh(auction)
        assert auction.end_time == original_end
        assert auction.total_extension_seconds == 0


def test_expired_auction_bid_is_rejected_without_extension(client):
    seller = register_and_login(
        client, "expired_seller", "expired_seller@example.com"
    )
    bidder = register_and_login(
        client, "expired_bidder", "expired_bidder@example.com"
    )
    auction_id = create_active_auction(client, seller)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        auction.end_time = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.session.commit()
        original_end = auction.end_time

    response = place_bid(client, auction_id, bidder, "1000.00")

    assert response.status_code == 400

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)
        db.session.refresh(auction)
        assert auction.end_time == original_end
        assert auction.total_extension_seconds == 0
        assert auction.highest_bid is None


def test_notification_broadcasts_continue_if_bid_update_fails(
    client, monkeypatch
):
    from app.bidding import service as bidding_service

    seller = register_and_login(
        client, "broadcast_seller", "broadcast_seller@example.com"
    )
    bidder1 = register_and_login(
        client, "broadcast_bidder1", "broadcast_bidder1@example.com"
    )
    bidder2 = register_and_login(
        client, "broadcast_bidder2", "broadcast_bidder2@example.com"
    )

    auction_id = create_active_auction(client, seller)

    first_bid = place_bid(client, auction_id, bidder1, "1000.00")
    assert first_bid.status_code in (200, 201)

    emitted_events = []

    def failing_emit(event, data, **kwargs):
        emitted_events.append(event)
        if event == "bid_update":
            raise RuntimeError("Simulated Socket.IO failure")

    monkeypatch.setattr(
        bidding_service.socketio, "emit", failing_emit
    )

    second_bid = place_bid(client, auction_id, bidder2, "1100.00")

    assert second_bid.status_code in (200, 201)
    assert "bid_update" in emitted_events
    assert "new_bid_notification" in emitted_events
    assert "outbid_notification" in emitted_events
