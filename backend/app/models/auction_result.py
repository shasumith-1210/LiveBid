from datetime import datetime, timezone

from ..extensions import db


class AuctionResult(db.Model):
    __tablename__ = "auction_results"

    id = db.Column(db.Integer, primary_key=True)

    auction_id = db.Column(
        db.Integer,
        db.ForeignKey("auctions.id"),
        nullable=False,
        unique=True
    )

    winner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    final_price = db.Column(
        db.Numeric(12, 2),
        nullable=True
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    auction = db.relationship(
        "Auction",
        backref=db.backref("result", uselist=False)
    )

    winner = db.relationship("User")

    __table_args__ = (
        db.CheckConstraint(
            "(winner_id IS NULL AND final_price IS NULL) OR "
            "(winner_id IS NOT NULL AND final_price IS NOT NULL AND final_price > 0)",
            name="ck_auction_result_winner_price_consistency"
        ),
    )

    def __repr__(self):
        return f"<AuctionResult auction={self.auction_id} winner={self.winner_id}>"