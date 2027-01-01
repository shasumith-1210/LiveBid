from datetime import datetime, timezone

from sqlalchemy import func, select

from ..extensions import db
from ..models import Auction, Bid

CATEGORIES = ("Electronics", "Fashion", "Home & Living", "Collectibles")
PRESETS = ("vintage", "watch", "headphones", "chair", "sneakers", "art", "laptop", "camera")


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def effective_status(auction):
    """Time decides, so a late or stopped scheduler never shows a wrong state."""
    if auction.status in ("cancelled", "completed"):
        return auction.status
    now = datetime.now(timezone.utc)
    if utc(auction.end_time) <= now:
        return "completed"
    return "active" if utc(auction.start_time) <= now else "upcoming"


def bid_counts(ids):
    query = select(Bid.auction_id, func.count()).where(Bid.auction_id.in_(ids)).group_by(Bid.auction_id)
    return dict(db.session.execute(query).all()) if ids else {}


def serialize(auction, count):
    money = lambda v: None if v is None else str(v)
    key = auction.image_key
    minimum = auction.starting_price if auction.highest_bid is None else auction.highest_bid + auction.minimum_increment
    return {
        "id": auction.id, "title": auction.title, "description": auction.description,
        "seller_id": auction.seller_id,
        "seller": {"id": auction.seller.id, "username": auction.seller.username, "full_name": auction.seller.full_name},
        "category": auction.category, "currency": auction.currency,
        "image": key[7:] if key and key.startswith("preset:") else None,
        "image_url": f"/api/uploads/{key}" if key and not key.startswith("preset:") else None,
        "starting_price": str(auction.starting_price), "minimum_increment": str(auction.minimum_increment),
        "highest_bid": money(auction.highest_bid), "highest_bidder_id": auction.highest_bidder_id,
        "minimum_next_bid": str(minimum), "bid_count": count,
        "start_time": utc(auction.start_time).isoformat(), "end_time": utc(auction.end_time).isoformat(),
        "status": effective_status(auction),
    }


def serialize_many(auctions):
    counts = bid_counts([a.id for a in auctions])
    return [serialize(a, counts.get(a.id, 0)) for a in auctions]
