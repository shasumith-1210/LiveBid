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
