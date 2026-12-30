from flask import Blueprint
from flask_jwt_extended import current_user, jwt_required
from sqlalchemy import func, select

from .auctions.serialize import serialize_many
from .extensions import db
from .models import Auction, Bid, WatchlistItem

me_bp = Blueprint("me", __name__, url_prefix="/api/me")


@me_bp.get("/auctions")
@jwt_required()
def my_auctions():
    rows = Auction.query.filter(
        Auction.seller_id == current_user.id,
        Auction.deleted_at.is_(None)
    ).order_by(Auction.created_at.desc()).limit(200).all()
    items = serialize_many(rows)

    for auction, item in zip(rows, items):
        item["deleted_at"] = auction.deleted_at.isoformat() if auction.deleted_at else None
        item["deleted_by_id"] = auction.deleted_by_id

    return {"auctions": items}


@me_bp.get("/bids")
@jwt_required()
def my_bids():
    mine = dict(db.session.execute(
        select(Bid.auction_id, func.max(Bid.amount))
        .where(Bid.bidder_id == current_user.id)
        .group_by(Bid.auction_id)
    ).all())

    rows = (Auction.query.filter(
                Auction.id.in_(mine),
                Auction.deleted_at.is_(None)
            ).order_by(Auction.end_time.desc()).limit(200).all())
    items = serialize_many(rows)
    for item in items:
        leading = item["highest_bidder_id"] == current_user.id
        ended = item["status"] == "completed"
        item["my_highest_bid"] = str(mine[item["id"]])
        item["outcome"] = ("won" if leading else "lost") if ended else ("leading" if leading else "outbid")
    return {"auctions": items}


@me_bp.get("/watchlist")
@jwt_required()
def watchlist():
    rows = (Auction.query.join(WatchlistItem, WatchlistItem.auction_id == Auction.id)
            .filter(
                WatchlistItem.user_id == current_user.id,
                Auction.deleted_at.is_(None)
            )
            .order_by(WatchlistItem.created_at.desc()).all())
    return {"auctions": serialize_many(rows)}


@me_bp.route("/watchlist/<int:auction_id>", methods=["PUT", "DELETE"])
@jwt_required()
def change_watchlist(auction_id):
    from flask import request
    auction = db.session.get(Auction, auction_id)
    if not auction:
        return {"error": "Auction not found"}, 404

    if request.method == "PUT" and auction.deleted_at is not None:
        return {"error": "Auction not found"}, 404

    item = db.session.get(WatchlistItem, (current_user.id, auction_id))
    if request.method == "PUT" and not item:
        db.session.add(WatchlistItem(user_id=current_user.id, auction_id=auction_id))
    elif request.method == "DELETE" and item:
        db.session.delete(item)
    db.session.commit()
    return {"watching": request.method == "PUT"}
