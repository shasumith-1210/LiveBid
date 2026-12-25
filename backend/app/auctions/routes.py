from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from sqlalchemy import select

from ..extensions import db
from ..models import Auction, User, AuctionResult

auctions_bp = Blueprint(
    "auctions",
    __name__,
    url_prefix="/api/auctions"
)


# CREATE AUCTION
@auctions_bp.post("/")
@jwt_required()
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
        start_value = data.get("start_time")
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

    now = datetime.now(timezone.utc)

    if start_time <= now:
        return {"error": "Auction start time must be in the future"}, 400

    if end_time <= start_time:
        return {"error": "Auction end time must be after start time"}, 400

    auction = Auction(
        seller_id=int(get_jwt_identity()),
        title=title,
        description=description,
        starting_price=starting_price,
        minimum_increment=minimum_increment,
        highest_bid=None,
        highest_bidder_id=None,
        start_time=start_time,
        end_time=end_time,
        status="upcoming"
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
    # Pagination parameters
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 10))
    except ValueError:
        return {"error": "Page and per_page must be integers"}, 400

    if page < 1 or per_page < 1 or per_page > 100:
        return {"error": "Invalid pagination values"}, 400

    # Base query
    query = Auction.query

    # Optional status filter
    status = request.args.get("status", "").strip().lower()

    if status:
        allowed_statuses = ["upcoming", "active", "completed","cancelled"]

        if status not in allowed_statuses:
            return {"error": "Invalid auction status"}, 400

        query = query.filter_by(status=status)

    # Optional title search
    search = request.args.get("search", "").strip()

    if search:
        query = query.filter(
            Auction.title.ilike(f"%{search}%")
        )

    # Sort newest auctions first
    query = query.order_by(Auction.created_at.desc(), Auction.id.desc())

    # Apply pagination
    pagination = query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    auctions = []

    for auction in pagination.items:
        auctions.append({
            "id": auction.id,
            "seller_id": auction.seller_id,
            "title": auction.title,
            "description": auction.description,
            "starting_price": str(auction.starting_price),
            "minimum_increment": str(auction.minimum_increment),
            "highest_bid": (
                str(auction.highest_bid)
                if auction.highest_bid is not None
                else None
            ),
            "highest_bidder_id": auction.highest_bidder_id,
            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "status": auction.status
        })

    return {
        "auctions": auctions,
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total_items": pagination.total,
            "total_pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_previous": pagination.has_prev
        }
    }, 200


# GET AUCTION DETAILS
@auctions_bp.get("/<int:auction_id>")
def get_auction(auction_id):
    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    # Calculate minimum next bid
    if auction.highest_bid is None:
        minimum_next_bid = auction.starting_price
    else:
        minimum_next_bid = (
            auction.highest_bid + auction.minimum_increment
        )

    return {
        "auction": {
            "id": auction.id,
            "title": auction.title,
            "description": auction.description,

            "seller": {
                "id": auction.seller.id,
                "username": auction.seller.username,
                "full_name": auction.seller.full_name
            },

            "starting_price": str(auction.starting_price),
            "minimum_increment": str(auction.minimum_increment),
            "highest_bid": (
                str(auction.highest_bid)
                if auction.highest_bid is not None
                else None
            ),
            "highest_bidder_id": auction.highest_bidder_id,
            "minimum_next_bid": str(minimum_next_bid),

            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "status": auction.status
        }
    }, 200


# UPDATE AUCTION
@auctions_bp.put("/<int:auction_id>")
@jwt_required()
def update_auction(auction_id):
    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    current_user_id = int(get_jwt_identity())

    if auction.seller_id != current_user_id:
        return {"error": "You are not allowed to update this auction"}, 403

    if auction.status != "upcoming":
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
        "end_time"
    }

    if not data:
        return {"error": "No update data provided"}, 400

    unexpected_fields = set(data.keys()) - allowed_fields

    if unexpected_fields:
        return {
            "error": "Invalid fields provided",
            "fields": list(unexpected_fields)
        }, 400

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

# CANCEL AUCTION
@auctions_bp.delete("/<int:auction_id>")
@jwt_required()
def cancel_auction(auction_id):
    user_id = int(get_jwt_identity())

    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    # Only the seller can cancel their auction
    if auction.seller_id != user_id:
        return {"error": "You are not allowed to cancel this auction"}, 403

    # Only upcoming auctions can be cancelled
    if auction.status != "upcoming":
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

    # Check whether the auction exists.
    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}, 404

    # Results are available only after completion.
    if auction.status != "completed":
        return {
            "error": "Auction has not been completed yet"
        }, 409

    # Fetch the auction result.
    result = db.session.execute(
        select(AuctionResult).where(
            AuctionResult.auction_id == auction_id
        )
    ).scalar_one_or_none()

    if not result:
        return {
            "error": "Auction result not found"
        }, 404

    # Fetch winner details if the auction received bids.
    winner = None

    if result.winner_id is not None:
        winner_user = db.session.get(User, result.winner_id)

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