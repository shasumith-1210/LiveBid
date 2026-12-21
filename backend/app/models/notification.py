from datetime import datetime, timezone

from ..extensions import db


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    auction_id = db.Column(
        db.Integer,
        db.ForeignKey("auctions.id"),
        nullable=True,
        index=True
    )

    bid_id = db.Column(
        db.Integer,
        db.ForeignKey("bids.id"),
        nullable=True
    )

    notification_type = db.Column(
        db.String(50),
        nullable=False
    )

    message = db.Column(
        db.String(500),
        nullable=False
    )

    is_read = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True
    )

    user = db.relationship(
        "User",
        backref=db.backref("notifications", lazy="dynamic")
    )

    auction = db.relationship(
        "Auction",
        backref=db.backref("notifications", lazy="dynamic")
    )

    bid = db.relationship("Bid")

    def __repr__(self):
        return f"<Notification user={self.user_id} type={self.notification_type}>"