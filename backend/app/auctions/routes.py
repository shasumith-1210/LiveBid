from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from sqlalchemy import select

from ..extensions import db
from ..auth.roles import seller_required
from ..models import Auction, User, AuctionResult, Bid
from ..scheduler.service import finalize_auction, broadcast_events
from .serialize import CATEGORIES, PRESETS, effective_status, serialize, serialize_many, bid_counts, utc

def read_extras(data, seller_id):
    """Return (changes, error) for category and image."""
    changes = {}
    if "category" in data:
        if data["category"] not in CATEGORIES:
            return None, "Unknown category"
        changes["category"] = data["category"]
    if data.get("image_key") is not None:
        key = data["image_key"]
        preset = isinstance(key, str) and key in [f"preset:{p}" for p in PRESETS]
        own = isinstance(key, str) and key.startswith(f"{seller_id}-") and "/" not in key
        if not (preset or own):
            return None, "Invalid image"
        changes["image_key"] = key
    return changes, None


auctions_bp = Blueprint(
    "auctions",
    __name__,
    url_prefix="/api/auctions"
)


# CREATE AUCTION
@auctions_bp.post("/")
@jwt_required()
@seller_required
def create_auction():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "Request body must be a JSON object"}, 400

    title = data.get("title")
    description = data.get("description")

    if not isinstance(title, str) or not title.strip():
        return {"error": "Title is required"}, 400

    if not isinstance(description, str) or not description.strip():
        return {"error": "Description is required"}, 400

    title = title.strip()
    description = description.strip()

    if len(title) > 150:
        return {"error": "Title cannot exceed 150 characters"}, 400

    if len(description) > 5000:
        return {"error": "Description cannot exceed 5000 characters"}, 400

    try:
        starting_price = Decimal(str(data.get("starting_price")))
        minimum_increment = Decimal(str(data.get("minimum_increment")))
    except (InvalidOperation, TypeError, ValueError):
        return {"error": "Prices must be valid numbers"}, 400

    if (
        not starting_price.is_finite()
        or not minimum_increment.is_finite()
    ):
        return {"error": "Prices must be finite numbers"}, 400

    if starting_price <= 0 or minimum_increment <= 0:
        return {"error": "Prices must be greater than zero"}, 400

    if (
        starting_price.as_tuple().exponent < -2
        or minimum_increment.as_tuple().exponent < -2
    ):
        return {"error": "Prices can have at most 2 decimal places"}, 400

    if (
        starting_price >= Decimal("10000000000")
        or minimum_increment >= Decimal("10000000000")
    ):
        return {"error": "Prices exceed the maximum allowed value"}, 400

    try:
        now = datetime.now(timezone.utc)
        # No start_time means "start now".
        start_value = data.get("start_time") or now.isoformat()
        end_value = data.get("end_time")

        if not isinstance(start_value, str) or not isinstance(end_value, str):
            raise ValueError("Times must be strings")

        start_time = datetime.fromisoformat(
            start_value.replace("Z", "+00:00")
        )
        end_time = datetime.fromisoformat(
            end_value.replace("Z", "+00:00")
        )
    except (ValueError, TypeError, AttributeError):
        return {"error": "Invalid start_time or end_time"}, 400

    if start_time.tzinfo is None or end_time.tzinfo is None:
        return {"error": "Times must include a timezone"}, 400

    start_time = start_time.astimezone(timezone.utc)
    end_time = end_time.astimezone(timezone.utc)

    if data.get("start_time") and start_time <= now:
        return {"error": "Auction start time must be in the future"}, 400

    if end_time <= start_time:
        return {"error": "Auction end time must be after start time"}, 400

    extras, error = read_extras(data, int(get_jwt_identity()))
    if error:
        return {"error": error}, 400

    auction = Auction(
        **extras,
        seller_id=int(get_jwt_identity()),
        title=title,
        description=description,
        starting_price=starting_price,
        minimum_increment=minimum_increment,
        highest_bid=None,
        highest_bidder_id=None,
        start_time=start_time,
        end_time=end_time,
        status="upcoming" if data.get("start_time") else "active"
    )

    try:
        db.session.add(auction)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "message": "Auction created successfully",
        "auction": {
            "id": auction.id,
            "seller_id": auction.seller_id,
            "title": auction.title,
            "description": auction.description,
            "starting_price": str(auction.starting_price),
            "minimum_increment": str(auction.minimum_increment),
            "highest_bid": None,
            "highest_bidder_id": None,
            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "status": auction.status
        }
    }, 201

# LIST AUCTIONS
@auctions_bp.get("/")
def list_auctions():
    args = request.args
    try:
        page = int(args.get("page", 1))
        per_page = int(args.get("per_page", 10))
    except ValueError:
        return {"error": "Page and per_page must be integers"}, 400
    if not 1 <= page <= 100000 or not 1 <= per_page <= 100:
        return {"error": "Invalid pagination values"}, 400

    now = datetime.now(timezone.utc)
    open_states = Auction.status.in_(["upcoming", "active"])
    filters = {
        "": [],
        "upcoming": [open_states, Auction.start_time > now],
        "active": [open_states, Auction.start_time <= now, Auction.end_time > now],
        "completed": [db.or_(Auction.status == "completed", db.and_(open_states, Auction.end_time <= now))],
        "cancelled": [Auction.status == "cancelled"],
    }
    status = args.get("status", "").strip().lower()
    if status not in filters:
        return {"error": "Invalid auction status"}, 400
    query = Auction.query.filter(Auction.deleted_at.is_(None), *filters[status])

    if args.get("category"):
        query = query.filter(Auction.category == args["category"])
    search = args.get("search", "").strip()[:100]
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        query = query.filter(db.or_(Auction.title.ilike(like, escape="\\"), Auction.description.ilike(like, escape="\\")))

    price = db.func.coalesce(Auction.highest_bid, Auction.starting_price)
    count = db.select(db.func.count(Bid.id)).where(Bid.auction_id == Auction.id).scalar_subquery()
    orders = {"newest": Auction.created_at.desc(), "ending": Auction.end_time.asc(),
              "lowest": price.asc(), "highest": price.desc(), "bids": count.desc()}
    order = args.get("sort", "newest")
    if order not in orders:
        return {"error": "Invalid sort"}, 400
    pagination = query.order_by(orders[order], Auction.id.desc()).paginate(page=page, per_page=per_page, error_out=False)

    return {
        "auctions": serialize_many(pagination.items),
        "server_time": now.isoformat(),
        "pagination": {
            "page": pagination.page, "per_page": pagination.per_page, "total_items": pagination.total,
            "total_pages": pagination.pages, "has_next": pagination.has_next, "has_previous": pagination.has_prev,
        },
    }, 200


# GET AUCTION DETAILS
@auctions_bp.get("/<int:auction_id>")
def get_auction(auction_id):
    auction = db.session.get(Auction, auction_id)
    if not auction or auction.deleted_at is not None:
        return {"error": "Auction not found"}, 404
    return {"auction": serialize(auction, bid_counts([auction.id]).get(auction.id, 0))}, 200


# UPDATE AUCTION
@auctions_bp.put("/<int:auction_id>")
@jwt_required()
@seller_required
def update_auction(auction_id):
    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    current_user_id = int(get_jwt_identity())

    if auction.seller_id != current_user_id:
        return {"error": "You are not allowed to update this auction"}, 403

    if auction.deleted_at is not None:
        return {"error": "Deleted auctions cannot be updated"}, 400

    if effective_status(auction) != "upcoming":
        return {"error": "Only upcoming auctions can be updated"}, 400

    if auction.highest_bid is not None:
        return {"error": "Auctions with bids cannot be updated"}, 400

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return {"error": "Request body must be a JSON object"}, 400

    allowed_fields = {
        "title",
        "description",
        "starting_price",
        "minimum_increment",
        "start_time",
        "end_time",
        "category",
        "image_key"
    }

    if not data:
        return {"error": "No update data provided"}, 400

    unexpected_fields = set(data.keys()) - allowed_fields

    if unexpected_fields:
        return {
            "error": "Invalid fields provided",
            "fields": list(unexpected_fields)
        }, 400

    extras, error = read_extras(data, current_user_id)
    if error:
        return {"error": error}, 400
    for name, value in extras.items():
        setattr(auction, name, value)

    # Validate title and description
    if "title" in data:
        title = data["title"]

        if not isinstance(title, str) or not title.strip():
            return {"error": "Title cannot be empty"}, 400

        if len(title.strip()) > 150:
            return {"error": "Title cannot exceed 150 characters"}, 400

        auction.title = title.strip()

    if "description" in data:
        description = data["description"]

        if not isinstance(description, str) or not description.strip():
            return {"error": "Description cannot be empty"}, 400

        if len(description.strip()) > 5000:
            return {"error": "Description cannot exceed 5000 characters"}, 400

        auction.description = description.strip()

    # Validate prices
    for field in ["starting_price", "minimum_increment"]:
        if field in data:
            try:
                price = Decimal(str(data[field]))
            except (InvalidOperation, TypeError, ValueError):
                return {"error": f"{field} must be a valid number"}, 400

            if not price.is_finite() or price <= 0:
                return {"error": f"{field} must be greater than zero"}, 400

            if price.as_tuple().exponent < -2:
                return {"error": f"{field} can have at most 2 decimal places"}, 400

            if price >= Decimal("10000000000"):
                return {"error": f"{field} exceeds the maximum allowed value"}, 400

            setattr(auction, field, price)

    # Validate auction times
    for field in ["start_time", "end_time"]:
        if field in data:
            try:
                value = datetime.fromisoformat(
                    data[field].replace("Z", "+00:00")
                )
            except (ValueError, TypeError, AttributeError):
                return {"error": f"Invalid {field}"}, 400

            if value.tzinfo is None:
                return {"error": f"{field} must include a timezone"}, 400

            setattr(auction, field, value.astimezone(timezone.utc))

   # Validate final time combination
    now = datetime.now(timezone.utc)

    # SQLite may return naive datetimes.
    # Our application stores auction times in UTC.
    start_time = auction.start_time
    end_time = auction.end_time

    if start_time.tzinfo is None:
        start_time = start_time.replace(tzinfo=timezone.utc)
    else:
        start_time = start_time.astimezone(timezone.utc)

    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=timezone.utc)
    else:
        end_time = end_time.astimezone(timezone.utc)

    if start_time <= now:
        return {"error": "start_time must be in the future"}, 400

    if end_time <= start_time:
        return {"error": "end_time must be after start_time"}, 400
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "message": "Auction updated successfully",
        "auction": {
            "id": auction.id,
            "title": auction.title,
            "description": auction.description,
            "starting_price": str(auction.starting_price),
            "minimum_increment": str(auction.minimum_increment),
            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "status": auction.status
        }
    }, 200



# SOFT DELETE AUCTION (SELLER)
@auctions_bp.delete("/<int:auction_id>/soft-delete")
@jwt_required()
@seller_required
def soft_delete_auction(auction_id):
    user_id = int(get_jwt_identity())

    auction = db.session.execute(
        select(Auction)
        .where(Auction.id == auction_id)
        .with_for_update()
    ).scalar_one_or_none()

    if auction is None:
        return {"error": "Auction not found"}, 404

    if auction.seller_id != user_id:
        return {"error": "You are not allowed to delete this auction"}, 403

    if auction.deleted_at is not None:
        return {"error": "Auction is already deleted"}, 400

    if effective_status(auction) != "upcoming":
        return {"error": "Only upcoming auctions can be deleted"}, 400

    bid_count = db.session.execute(
        select(db.func.count(Bid.id)).where(Bid.auction_id == auction_id)
    ).scalar_one()

    if bid_count:
        return {"error": "Auctions with bids cannot be deleted"}, 400

    auction.deleted_at = datetime.now(timezone.utc)
    auction.deleted_by_id = user_id

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "message": "Auction deleted successfully",
        "auction_id": auction.id,
        "deleted_at": auction.deleted_at.isoformat(),
    }, 200

# CANCEL AUCTION
@auctions_bp.delete("/<int:auction_id>")
@jwt_required()
@seller_required
def cancel_auction(auction_id):
    user_id = int(get_jwt_identity())

    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    if auction.deleted_at is not None:
        return {"error": "Deleted auctions cannot be cancelled"}, 400

    # Only the seller can cancel their auction
    if auction.seller_id != user_id:
        return {"error": "You are not allowed to cancel this auction"}, 403

    # Only upcoming auctions can be cancelled
    if effective_status(auction) != "upcoming":
        return {"error": "Only upcoming auctions can be cancelled"}, 400

    # An auction with bids cannot be cancelled
    if auction.highest_bid is not None:
        return {"error": "Auctions with bids cannot be cancelled"}, 400

    auction.status = "cancelled"

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "message": "Auction cancelled successfully",
        "auction_id": auction.id,
        "status": auction.status
    }, 200

# Get the result of a completed auction
@auctions_bp.get("/<int:auction_id>/result")
def get_auction_result(auction_id):

    auction = db.session.get(Auction, auction_id)

    if not auction or auction.deleted_at is not None:
        return {"error": "Auction not found"}, 404

    events = []

    # Finalize an expired auction if the scheduler has not done so yet.
    if (
        auction.status in ("upcoming", "active")
        and utc(auction.end_time) <= datetime.now(timezone.utc)
    ):
        try:
            auction = db.session.execute(
                select(Auction)
                .where(Auction.id == auction_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).scalar_one_or_none()

            if not auction or auction.deleted_at is not None:
                db.session.rollback()
                return {"error": "Auction not found"}, 404

            if (
                auction.status in ("upcoming", "active")
                and utc(auction.end_time) <= datetime.now(timezone.utc)
            ):
                events = finalize_auction(auction)
                db.session.commit()
            else:
                db.session.rollback()

        except Exception:
            db.session.rollback()
            raise

        broadcast_events(events)

    if auction.status != "completed":
        return {
            "error": "Auction has not been completed yet"
        }, 409

    result = db.session.execute(
        select(AuctionResult).where(
            AuctionResult.auction_id == auction_id
        )
    ).scalar_one_or_none()

    if not result:
        return {
            "error": "Auction result not found"
        }, 404

    winner = None

    if result.winner_id is not None:
        winner_user = db.session.get(User, result.winner_id)

        if winner_user:
            winner = {
                "id": winner_user.id,
                "username": winner_user.username,
                "full_name": winner_user.full_name
            }

    return {
        "auction_id": auction_id,
        "status": auction.status,
        "winner": winner,
        "final_price": (
            str(result.final_price)
            if result.final_price is not None
            else None
        ),
        "completed_at": result.completed_at.isoformat()
    }, 200