import logging
from datetime import datetime, timezone

from sqlalchemy import select

from ..extensions import db, socketio
from ..models import Auction, AuctionResult, Bid, Notification

logger = logging.getLogger(__name__)


def finalize_auction(auction):
    """
    Finalize one expired auction.

    The caller must hold a row-level lock on the auction.
    This function does not commit or broadcast events.
    """

    existing_result = db.session.execute(
        select(AuctionResult).where(
            AuctionResult.auction_id == auction.id
        )
    ).scalar_one_or_none()

    if existing_result:
        auction.status = "completed"
        return []

    auction.status = "completed"

    result = AuctionResult(
        auction_id=auction.id,
        winner_id=auction.highest_bidder_id,
        final_price=auction.highest_bid
    )
    db.session.add(result)

    winner = auction.highest_bidder_id
    title = auction.title
    events = []

    bidders = db.session.execute(
        select(Bid.bidder_id)
        .where(Bid.auction_id == auction.id)
        .distinct()
    ).scalars().all()

    # Notify every bidder about the final result.
    for bidder_id in bidders:
        if bidder_id == winner:
            kind = "auction_won"
            message = f"You won '{title}'."
        else:
            kind = "auction_lost"
            message = f"'{title}' has ended. You did not win."

        db.session.add(Notification(
            user_id=bidder_id,
            auction_id=auction.id,
            notification_type=kind,
            message=message
        ))

        events.append((
            f"user_{bidder_id}",
            {
                "auction_id": auction.id,
                "type": kind,
                "message": message
            }
        ))

    # Notify the seller.
    seller_message = (
        f"'{title}' has ended "
        + ("with a winner." if winner else "without any bids.")
    )

    db.session.add(Notification(
        user_id=auction.seller_id,
        auction_id=auction.id,
        notification_type="auction_ended",
        message=seller_message
    ))

    events.append((
        f"user_{auction.seller_id}",
        {
            "auction_id": auction.id,
            "type": "auction_ended",
            "message": seller_message
        }
    ))

    return events


def broadcast_events(events):
    """Broadcast committed auction events."""

    for room, payload in events:
        try:
            socketio.emit(
                "auction_result_notification",
                payload,
                room=room
            )
        except Exception:
            logger.exception(
                "Auction result notification broadcast failed for room %s",
                room
            )


def process_auctions():
    """
    Activate upcoming auctions and complete expired auctions.
    Persist notifications and broadcast live events after commit.
    """

    now = datetime.now(timezone.utc)
    events = []

    # Activate upcoming auctions that have started but not ended.
    upcoming_auctions = db.session.execute(
        select(Auction)
        .where(
            Auction.deleted_at.is_(None),
            Auction.status == "upcoming",
            Auction.start_time <= now,
            Auction.end_time > now
        )
        .with_for_update(skip_locked=True)
    ).scalars().all()

    for auction in upcoming_auctions:
        auction.status = "active"

    # Lock expired auctions before finalizing them.
    expired_auctions = db.session.execute(
        select(Auction)
        .where(
            Auction.deleted_at.is_(None),
            Auction.status.in_(["upcoming", "active"]),
            Auction.end_time <= now
        )
        .with_for_update(skip_locked=True)
    ).scalars().all()

    for auction in expired_auctions:
        events.extend(finalize_auction(auction))

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    # Broadcast only after a successful commit.
    broadcast_events(events)

    return {
        "activated": len(upcoming_auctions),
        "completed": len(expired_auctions)
    }
