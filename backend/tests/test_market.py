import io
import threading
from datetime import datetime, timedelta, timezone

import pytest

from flask_jwt_extended import create_refresh_token
from app.extensions import db, socketio
from app.models import Auction, Bid, User
from app.scheduler.service import process_auctions

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def user(client, name, role="buyer"):
    client.post("/api/auth/register", json=dict(
        username=name,
        email=name + "@x.com",
        password="password123",
        full_name=name,
        account_type=role
    ))

    # Verify normal test accounts before login.
    with client.application.app_context():
        account = db.session.execute(
            db.select(User).where(User.username == name)
        ).scalar_one()

        account.is_verified = True
        db.session.commit()

    response = client.post(
        "/api/auth/login",
        json=dict(identifier=name, password="password123")
    )

    assert response.status_code == 200, response.get_json()

    token = response.get_json()["access_token"]
    return {"Authorization": "Bearer " + token}


def listing(client, headers, **extra):
    body = dict(title="Lamp 100%", description="d", starting_price="100", minimum_increment="10",
                category="Fashion", end_time=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(), **extra)
    return client.post("/api/auctions/", json=body, headers=headers)


def bid(client, auction_id, headers, amount):
    return client.post(f"/api/auctions/{auction_id}/bids", json={"amount": amount}, headers=headers)


def end(auction_id):
    db.session.get(Auction, auction_id).end_time = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.session.commit()


def test_list_filters_and_start_now(client):
    seller = user(client, "seller", "seller")
    made = listing(client, seller)
    assert made.status_code == 201 and made.get_json()["auction"]["status"] == "active"
    get = lambda q: client.get("/api/auctions/?" + q).get_json()
    item = get("status=active&category=Fashion&search=100%25&sort=lowest")["auctions"][0]
    assert item["currency"] == "INR" and item["bid_count"] == 0 and item["seller"]["username"] == "seller"
    assert get("category=Electronics")["auctions"] == [] and get("search=_%25_zz")["auctions"] == []
    assert client.get("/api/auctions/?sort=bad").status_code == 400
    assert listing(client, seller, image_key="999-other.png").status_code == 400
    end(item["id"])  # scheduler has not run
    assert get("status=active")["auctions"] == [] and get("status=completed")["auctions"][0]["status"] == "completed"


def test_bid_close_winner_and_notifications(client):
    seller, amy, ben = user(client, "seller", "seller"), user(client, "amy"), user(client, "ben")
    number = listing(client, seller).get_json()["auction"]["id"]
    assert bid(client, number, seller, "100").status_code == 400
    assert bid(client, number, amy, "99").status_code == 400
    assert bid(client, number, amy, "100").status_code == 201
    assert bid(client, number, ben, "105").status_code == 400
    assert bid(client, number, ben, "110").status_code == 201
    mine = lambda h: client.get("/api/me/bids", headers=h).get_json()["auctions"][0]["outcome"]
    assert mine(amy) == "outbid" and mine(ben) == "leading"
    end(number)
    assert bid(client, number, amy, "200").status_code == 400
    assert process_auctions()["completed"] == 1 and process_auctions()["completed"] == 0
    assert mine(amy) == "lost" and mine(ben) == "won"
    assert client.get(f"/api/auctions/{number}/result").get_json()["winner"]["username"] == "ben"
    kinds = lambda h: sorted(n["type"] for n in client.get("/api/notifications/", headers=h).get_json()["notifications"])
    assert kinds(ben) == ["auction_won"]
    assert kinds(amy) == ["auction_lost", "outbid"]
    assert kinds(seller) == ["auction_ended", "new_bid", "new_bid"]
    note = client.get("/api/notifications/", headers=ben).get_json()["notifications"][0]["id"]
    assert client.delete(f"/api/notifications/{note}", headers=amy).status_code == 404
    assert client.delete(f"/api/notifications/{note}", headers=ben).status_code == 200


def test_watchlist_is_private(client):
    seller = user(client, "seller", "seller")
    amy = user(client, "amy")
    ben = user(client, "ben")

    number = listing(client, seller).get_json()["auction"]["id"]
    url = f"/api/me/watchlist/{number}"

    # Authentication is required.
    assert client.get("/api/me/watchlist").status_code == 401
    assert client.put(url).status_code == 401

    # Nonexistent auctions cannot be added.
    assert client.put("/api/me/watchlist/999999", headers=amy).status_code == 404

    # Adding the same auction twice must not create duplicates.
    assert client.put(url, headers=amy).status_code == 200
    assert client.put(url, headers=amy).status_code == 200

    assert len(client.get("/api/me/watchlist", headers=amy)
               .get_json()["auctions"]) == 1

    # Watchlists must remain private.
    assert client.get("/api/me/watchlist", headers=ben) \
        .get_json()["auctions"] == []

    # Removing an item must work.
    response = client.delete(url, headers=amy)
    assert response.status_code == 200
    assert response.get_json()["watching"] is False

    assert client.get("/api/me/watchlist", headers=amy) \
        .get_json()["auctions"] == []

    # Repeated removal must remain safe.
    assert client.delete(url, headers=amy).status_code == 200


def test_upload_checks_content_and_role(client, app, tmp_path):
    app.config["UPLOAD_DIR"] = str(tmp_path)
    seller, amy = user(client, "seller", "seller"), user(client, "amy")
    send = lambda h, data: client.post("/api/uploads/", headers=h, data={"file": (io.BytesIO(data), "a.png")})
    assert send(amy, PNG).status_code == 403
    assert send(seller, b"<svg onload=alert(1)>").status_code == 400
    assert send(seller, PNG + b"0" * 2_100_000).status_code == 400
    key = send(seller, PNG).get_json()["key"]
    assert client.get("/api/uploads/" + key).data == PNG
    assert listing(client, seller, image_key=key).status_code == 201


def test_socket_live_updates_and_signed_out_token(client, app):
    seller, amy = user(client, "seller", "seller"), user(client, "amy")
    number = listing(client, seller).get_json()["auction"]["id"]
    token = amy["Authorization"].split()[1]
    live = socketio.test_client(app, auth={"token": token})
    assert live.is_connected()
    live.emit("join_auction", {"auction_id": number}, callback=True)
    bid(client, number, amy, "100")
    assert any(e["name"] == "bid_update" for e in live.get_received())
    csrf = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200

    # Logout must disconnect an already-connected socket.
    assert not live.is_connected()

    # The revoked access token must not reconnect.
    assert not socketio.test_client(app, auth={"token": token}).is_connected()


def test_concurrent_bidding(client, app):
    if db.engine.dialect.name != "postgresql":
        pytest.skip("needs PostgreSQL row locks")
    seller = user(client, "seller", "seller")
    number = listing(client, seller).get_json()["auction"]["id"]
    bidders = [user(client, f"bidder{i}") for i in range(4)]

    def race(amounts):
        results, gate = [], threading.Barrier(len(amounts))

        def attempt(headers, amount):
            other = app.test_client()
            gate.wait()
            results.append(bid(other, number, headers, amount).status_code)

        threads = [threading.Thread(target=attempt, args=(bidders[i], a)) for i, a in enumerate(amounts)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        db.session.rollback()
        return sorted(results)

    assert race(["100"] * 4) == [201, 400, 400, 400]
    race(["110", "120", "130", "140"])
    amounts = [b.amount for b in Bid.query.order_by(Bid.id).all()]
    assert all(later >= earlier + 10 for earlier, later in zip(amounts, amounts[1:]))
    assert db.session.get(Auction, number).highest_bid == amounts[-1]

def test_socket_rejects_refresh_type_jwt(client, app):

    headers = user(client, "socket_refresh_test")

    with app.app_context():
        account = User.query.filter_by(
            username="socket_refresh_test"
        ).first()

        refresh_jwt = create_refresh_token(
            identity=str(account.id)
        )

    live = socketio.test_client(
        app,
        auth={"token": refresh_jwt}
    )

    assert not live.is_connected()
