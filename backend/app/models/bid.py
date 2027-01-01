from datetime import datetime, timezone

from ..extensions import db


class Bid(db.Model):
    __tablename__ = "bids"

    id = db.Column(db.Integer, primary_key=True)

    auction_id = db.Column(
        db.Integer,
        db.ForeignKey("auctions.id"),
        nullable=False,
        index=True
    )

    bidder_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    amount = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True
    )

    auction = db.relationship(
        "Auction",
        backref=db.backref("bids", lazy="dynamic")
    )

    bidder = db.relationship(
        "User",
        backref="bids_placed"
    )

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_bid_amount_positive"
        ),
        db.Index(
            "ix_bids_auction_created_id",
            "auction_id",
            "created_at",
            "id"
        ),
    )

    def __repr__(self):
        return f"<Bid auction={self.auction_id} amount={self.amount}>"