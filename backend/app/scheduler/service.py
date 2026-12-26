
from datetime import datetime, timezone

from sqlalchemy import select

from ..extensions import db
from ..models import Auction, AuctionResult, Bid, Notification


def process_auctions():
    """
    Activate upcoming auctions and complete expired auctions.
    """

    now = datetime.now(timezone.utc)

    # Activate auctions that have started but not yet ended.
    upcoming_auctions = db.session.execute(
        select(Auction)
        .where(
            Auction.status == "upcoming",
            Auction.start_time <= now,
            Auction.end_time > now
        )
        .with_for_update(skip_locked=True)
    ).scalars().all()

    for auction in upcoming_auctions:
        auction.status = "active"

    # Complete all expired auctions, including those that
    # remained upcoming while the scheduler was offline.
    expired_auctions = db.session.execute(
        select(Auction)
        .where(
            Auction.status.in_(["upcoming", "active"]),
            Auction.end_time <= now
        )
        .with_for_update(skip_locked=True)
    ).scalars().all()

    for auction in expired_auctions:
        auction.status = "completed"

        result = AuctionResult(
            auction_id=auction.id,
            winner_id=auction.highest_bidder_id,
            final_price=auction.highest_bid
        )

        db.session.add(result)

        def notify(user_id, kind, message):
            db.session.add(Notification(user_id=user_id, auction_id=auction.id,
                                        notification_type=kind, message=message))

        winner = auction.highest_bidder_id
        title = auction.title
        bidders = db.session.execute(select(Bid.bidder_id).where(Bid.auction_id == auction.id).distinct()).scalars()
        for bidder in bidders:
            if bidder == winner:
                notify(bidder, "auction_won", f"You won '{title}'.")
            else:
                notify(bidder, "auction_lost", f"'{title}' has ended. You did not win.")
        notify(auction.seller_id, "auction_ended",
               f"'{title}' has ended " + ("with a winner." if winner else "without any bids."))

    db.session.commit()

    return {
        "activated": len(upcoming_auctions),
        "completed": len(expired_auctions)
    }
