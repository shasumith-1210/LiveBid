import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from ..extensions import db, socketio
from ..models import Auction, Bid, Notification, User

logger = logging.getLogger(__name__)


class BidError(Exception):
    """Raised when a bid cannot be accepted."""
    pass


def place_bid(auction_id, bidder_id, amount):
    """
    Place a bid safely using PostgreSQL row-level locking.

    The auction row is locked until the transaction commits,
    preventing simultaneous bids from updating the same auction.
    """
    bidder = db.session.get(User, bidder_id)

    if not bidder or not bidder.is_active:
        raise BidError("Account is inactive")

    if not bidder.is_verified:
        raise BidError("Please verify your email before placing bids")

    try:
        bid_amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        raise BidError("Invalid bid amount")

    if not bid_amount.is_finite() or bid_amount <= 0:
        raise BidError("Bid amount must be greater than zero")

    if bid_amount.as_tuple().exponent < -2:
        raise BidError("Bid amount can have at most 2 decimal places")

    if bid_amount > Decimal("9999999999.99"):
        raise BidError("Bid amount exceeds the maximum allowed value")

    try:
        statement = (
            select(Auction)
            .where(Auction.id == auction_id)
            .with_for_update()
        )

        auction = db.session.execute(statement).scalar_one_or_none()

        if not auction:
            raise BidError("Auction not found")

        if auction.seller_id == bidder_id:
            raise BidError("Sellers cannot bid on their own auctions")

        now = datetime.now(timezone.utc)

        start_time = auction.start_time
        end_time = auction.end_time

        if start_time.tzinfo is None:
            start_time = start_time.replace(tzinfo=timezone.utc)

        if end_time.tzinfo is None:
            end_time = end_time.replace(tzinfo=timezone.utc)

        if now < start_time:
            raise BidError("Auction has not started yet")

        if now >= end_time:
            raise BidError("Auction has ended")

        if auction.status not in ("upcoming", "active"):
            raise BidError("Auction is not active")

        auction.status = "active"

        if auction.highest_bid is None:
            minimum_bid = auction.starting_price
        else:
            minimum_bid = auction.highest_bid + auction.minimum_increment

        if bid_amount < minimum_bid:
            raise BidError(f"Bid must be at least {minimum_bid:.2f}")

        previous_bidder_id = auction.highest_bidder_id

        bid = Bid(
            auction_id=auction.id,
            bidder_id=bidder_id,
            amount=bid_amount
        )

        db.session.add(bid)
        db.session.flush()

        auction.highest_bid = bid_amount
        auction.highest_bidder_id = bidder_id

        # Notify the previous highest bidder if they have been outbid.
        if (
            previous_bidder_id is not None
            and previous_bidder_id != bidder_id
        ):
            db.session.add(Notification(
                user_id=previous_bidder_id,
                auction_id=auction.id,
                bid_id=bid.id,
                notification_type="outbid",
                message=f"You have been outbid on '{auction.title}'."
            ))

        # Persist a notification for the seller.
        seller_message = f"New bid received on '{auction.title}'."

        db.session.add(Notification(
            user_id=auction.seller_id,
            auction_id=auction.id,
            bid_id=bid.id,
            notification_type="new_bid",
            message=seller_message
        ))

        db.session.commit()

        # Broadcast events only after the database transaction commits.
        try:
            socketio.emit(
                "bid_update",
                {
                    "auction_id": auction.id,
                    "bid_id": bid.id,
                    "amount": str(bid.amount),
                    "highest_bid": str(auction.highest_bid),
                    "highest_bidder_id": auction.highest_bidder_id,
                    "minimum_next_bid": str(
                        auction.highest_bid + auction.minimum_increment
                    )
                },
                room=f"auction_{auction.id}"
            )

            # Send an instant notification to the seller.
            socketio.emit(
                "new_bid_notification",
                {
                    "auction_id": auction.id,
                    "bid_id": bid.id,
                    "message": seller_message,
                    "amount": str(bid.amount)
                },
                room=f"user_{auction.seller_id}"
            )

            # Send an instant notification to the previous bidder.
            if (
                previous_bidder_id is not None
                and previous_bidder_id != bidder_id
            ):
                socketio.emit(
                    "outbid_notification",
                    {
                        "auction_id": auction.id,
                        "bid_id": bid.id,
                        "message": f"You have been outbid on '{auction.title}'.",
                        "new_highest_bid": str(auction.highest_bid)
                    },
                    room=f"user_{previous_bidder_id}"
                )

        except Exception:
            logger.exception(
                "Socket.IO broadcast failed for auction %s, bid %s",
                auction.id,
                bid.id
            )

        return {
            "bid_id": bid.id,
            "auction_id": auction.id,
            "bidder_id": bidder_id,
            "amount": str(bid.amount),
            "highest_bid": str(auction.highest_bid),
            "highest_bidder_id": auction.highest_bidder_id,
            "minimum_next_bid": str(
                auction.highest_bid + auction.minimum_increment
            )
        }

    except BidError:
        db.session.rollback()
        raise

    except Exception:
        db.session.rollback()
        raise
