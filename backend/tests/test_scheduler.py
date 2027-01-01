
from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import Auction, AuctionResult, Bid, Notification, User
from app.scheduler.service import process_auctions


def register_and_login(client, username, email):
    client.post("/api/auth/register", json={
        "username": username,
        "email": email,
        "password": "TestPass123!",
        "full_name": username.title(),
        "account_type": "seller"
    })

    # Verify normal test accounts before login.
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


def create_test_auction(client, headers):
    now = datetime.now(timezone.utc)

    response = client.post(
        "/api/auctions/",
        json={
            "title": "Scheduler Test Auction",
            "description": "Testing auction scheduler",
            "starting_price": "1000.00",
            "minimum_increment": "100.00",
            "start_time": (now + timedelta(hours=1)).isoformat(),
            "end_time": (now + timedelta(hours=2)).isoformat()
        },
        headers=headers
    )

    return response.json["auction"]["id"]


def test_scheduler_activates_upcoming_auction(client):
    headers = register_and_login(
        client, "scheduler_seller1", "scheduler1@example.com"
    )

    auction_id = create_test_auction(client, headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        now = datetime.now(timezone.utc)
        auction.status = "upcoming"
        auction.start_time = now - timedelta(minutes=1)
        auction.end_time = now + timedelta(hours=1)
        db.session.commit()

        result = process_auctions()

        updated_auction = db.session.get(Auction, auction_id)

        assert updated_auction.status == "active"
        assert result["activated"] == 1
        assert result["completed"] == 0


def test_scheduler_completes_expired_auction_without_bids(client):
    headers = register_and_login(
        client, "scheduler_seller2", "scheduler2@example.com"
    )

    auction_id = create_test_auction(client, headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        now = datetime.now(timezone.utc)
        auction.status = "active"
        auction.start_time = now - timedelta(hours=2)
        auction.end_time = now - timedelta(minutes=1)
        db.session.commit()

        result = process_auctions()

        updated_auction = db.session.get(Auction, auction_id)
        auction_result = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalar_one_or_none()

        assert updated_auction.status == "completed"
        assert auction_result is not None
        assert auction_result.winner_id is None
        assert auction_result.final_price is None
        assert result["completed"] == 1


def test_scheduler_completes_auction_with_winner(client):
    seller_headers = register_and_login(
        client, "scheduler_seller3", "scheduler3@example.com"
    )

    register_and_login(
        client, "scheduler_bidder3", "scheduler_bidder3@example.com"
    )

    auction_id = create_test_auction(client, seller_headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        bidder = db.session.execute(
            db.select(User).where(
                User.username == "scheduler_bidder3"
            )
        ).scalar_one()

        now = datetime.now(timezone.utc)

        auction.status = "active"
        auction.start_time = now - timedelta(hours=2)
        auction.end_time = now - timedelta(minutes=1)
        auction.highest_bid = 1500
        auction.highest_bidder_id = bidder.id

        db.session.commit()

        process_auctions()

        auction_result = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalar_one()

        assert auction_result.winner_id == bidder.id
        assert float(auction_result.final_price) == 1500.00


def test_scheduler_completes_expired_upcoming_auction(client):
    headers = register_and_login(
        client, "scheduler_seller4", "scheduler4@example.com"
    )

    auction_id = create_test_auction(client, headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        now = datetime.now(timezone.utc)
        auction.status = "upcoming"
        auction.start_time = now - timedelta(hours=2)
        auction.end_time = now - timedelta(minutes=1)
        db.session.commit()

        process_auctions()

        updated_auction = db.session.get(Auction, auction_id)

        assert updated_auction.status == "completed"

        auction_result = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalar_one()

        assert auction_result.winner_id is None
        assert auction_result.final_price is None


def test_scheduler_finalization_is_idempotent(client):
    seller_headers = register_and_login(
        client, "scheduler_seller5", "scheduler5@example.com"
    )

    register_and_login(
        client, "scheduler_bidder5", "scheduler_bidder5@example.com"
    )

    auction_id = create_test_auction(client, seller_headers)

    with client.application.app_context():
        auction = db.session.get(Auction, auction_id)

        bidder = db.session.execute(
            db.select(User).where(
                User.username == "scheduler_bidder5"
            )
        ).scalar_one()

        now = datetime.now(timezone.utc)
        auction.status = "active"
        auction.start_time = now - timedelta(hours=2)
        auction.end_time = now - timedelta(minutes=1)
        auction.highest_bid = 1500
        auction.highest_bidder_id = bidder.id

        db.session.add(Bid(
            auction_id=auction.id,
            bidder_id=bidder.id,
            amount=1500
        ))

        db.session.commit()

        first_run = process_auctions()
        second_run = process_auctions()

        results = db.session.execute(
            db.select(AuctionResult).where(
                AuctionResult.auction_id == auction_id
            )
        ).scalars().all()

        notifications = db.session.execute(
            db.select(Notification).where(
                Notification.auction_id == auction_id,
                Notification.notification_type.in_([
                    "auction_won",
                    "auction_lost",
                    "auction_ended"
                ])
            )
        ).scalars().all()

        assert first_run["completed"] == 1
        assert second_run["completed"] == 0
        assert len(results) == 1

        assert len(notifications) == 2
        assert sum(
            n.notification_type == "auction_won"
            for n in notifications
        ) == 1
        assert sum(
            n.notification_type == "auction_ended"
            for n in notifications
        ) == 1
