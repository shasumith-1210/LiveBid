from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from .service import place_bid, BidError

from sqlalchemy import select, desc
from ..extensions import db
from ..models import Auction, Bid, User
from ..extensions import limiter

bidding_bp = Blueprint("bidding", __name__, url_prefix="/api/auctions")


@bidding_bp.post("/<int:auction_id>/bids")
@jwt_required()
@limiter.limit("30 per minute")
def create_bid(auction_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return {"error": "Bid amount is required"}, 400

    amount = data.get("amount")

    if amount is None:
        return {"error": "Bid amount is required"}, 400

    bidder_id = int(get_jwt_identity())

    try:
        result = place_bid(
            auction_id=auction_id,
            bidder_id=bidder_id,
            amount=amount
        )

        return {
            "message": "Bid placed successfully",
            "bid": result
        }, 201

    except BidError as error:
        message = str(error)

        if message == "Auction not found":
            return {"error": message}, 404

        if message == "Please verify your email before placing bids":
            return {"error": message, "code": "EMAIL_NOT_VERIFIED"}, 403

        if message == "Account is inactive":
            return {"error": message}, 403

        return {"error": message}, 400

    except Exception:
        # The service already rolls back failed transactions.
        # Do not expose internal database errors to clients.
        return {"error": "An unexpected error occurred"}, 500

# Get bid history for an auction (newest bids first)
@bidding_bp.get("/<int:auction_id>/bids")
def get_bid_history(auction_id):
    # Check whether the auction exists.
    auction = db.session.get(Auction, auction_id)

    if not auction or auction.deleted_at is not None:
        return {"error": "Auction not found"}, 404

    # Fetch bids, newest first.
    statement = (
        select(Bid, User)
        .join(User, Bid.bidder_id == User.id)
        .where(Bid.auction_id == auction_id)
        .order_by(desc(Bid.created_at), desc(Bid.id))
    )

    results = db.session.execute(statement).all()

    bids = []

    for bid, bidder in results:
        bids.append({
            "bid_id": bid.id,
            "bidder": {
                "id": bidder.id,
                "username": bidder.username
            },
            "amount": str(bid.amount),
            "created_at": bid.created_at.isoformat()
        })

    return {
        "auction_id": auction_id,
        "total_bids": len(bids),
        "bids": bids
    }, 200