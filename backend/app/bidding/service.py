import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from flask import current_app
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

    The auction row remains locked until commit. A valid bid close to
    the deadline may extend the auction, subject to the configured cap.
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

        if auction.deleted_at is not None:
            raise BidError("Auction is no longer available")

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

        # Apply anti-sniping only after the bid has passed validation.
        trigger_seconds = max(
            0, current_app.config["ANTI_SNIPE_TRIGGER_SECONDS"]
        )
        extension_seconds = max(
            0, current_app.config["ANTI_SNIPE_EXTENSION_SECONDS"]
        )
        maximum_extension = max(
            0,
            current_app.config["ANTI_SNIPE_MAX_TOTAL_EXTENSION_SECONDS"]
        )

        total_extension = int(auction.total_extension_seconds or 0)
        applied_extension = 0
        remaining_seconds = (end_time - now).total_seconds()

        if (
            remaining_seconds <= trigger_seconds
            and extension_seconds > 0
            and total_extension < maximum_extension
        ):
            applied_extension = min(
                extension_seconds,
                maximum_extension - total_extension
            )

            end_time += timedelta(seconds=applied_extension)
            auction.end_time = end_time
            auction.total_extension_seconds = (
                total_extension + applied_extension
            )

        total_extension = int(auction.total_extension_seconds or 0)
        end_time_iso = end_time.isoformat()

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

        # Capture values before commit expires ORM objects.
        auction_id_value = auction.id
        bid_id_value = bid.id
        seller_id_value = auction.seller_id
        auction_title = auction.title
        bid_amount_value = str(bid.amount)
        highest_bid = str(auction.highest_bid)
        highest_bidder_id = auction.highest_bidder_id
        minimum_next_bid = str(
            auction.highest_bid + auction.minimum_increment
        )

        # Save the bid and any deadline extension atomically.
        db.session.commit()

        # Broadcast each event independently after the database commit.
        # A failure in one broadcast must not block the remaining events.
        events = [
            (
                "bid_update",
                {
                    "auction_id": auction_id_value,
                    "bid_id": bid_id_value,
                    "amount": bid_amount_value,
                    "highest_bid": highest_bid,
                    "highest_bidder_id": highest_bidder_id,
                    "minimum_next_bid": minimum_next_bid,
                    "end_time": end_time_iso,
                    "auction_extended": applied_extension > 0,
                    "extension_seconds": applied_extension,
                    "total_extension_seconds": total_extension
                },
                f"auction_{auction_id_value}"
            ),
            (
                "new_bid_notification",
                {
                    "auction_id": auction_id_value,
                    "bid_id": bid_id_value,
                    "message": seller_message,
                    "amount": bid_amount_value
                },
                f"user_{seller_id_value}"
            )
        ]

        if (
            previous_bidder_id is not None
            and previous_bidder_id != bidder_id
        ):
            events.append((
                "outbid_notification",
                {
                    "auction_id": auction_id_value,
                    "bid_id": bid_id_value,
                    "message": f"You have been outbid on '{auction_title}'.",
                    "new_highest_bid": highest_bid
                },
                f"user_{previous_bidder_id}"
            ))

        for event_name, payload, room in events:
            try:
                socketio.emit(event_name, payload, room=room)
            except Exception:
                logger.exception(
                    "Socket.IO event %s failed for auction %s, bid %s",
                    event_name,
                    auction_id_value,
                    bid_id_value
                )

        return {
            "bid_id": bid_id_value,
            "auction_id": auction_id_value,
            "bidder_id": bidder_id,
            "amount": bid_amount_value,
            "highest_bid": highest_bid,
            "highest_bidder_id": highest_bidder_id,
            "minimum_next_bid": minimum_next_bid,
            "end_time": end_time_iso,
            "auction_extended": applied_extension > 0,
            "extension_seconds": applied_extension,
            "total_extension_seconds": total_extension
        }

    except BidError:
        db.session.rollback()
        raise

    except Exception:
        db.session.rollback()
        raise
