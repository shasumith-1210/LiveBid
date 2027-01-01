from datetime import datetime, timezone

from ..extensions import db


class Auction(db.Model):
    __tablename__ = "auctions"

    id = db.Column(db.Integer, primary_key=True)

    seller_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    starting_price = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    minimum_increment = db.Column(
        db.Numeric(12, 2),
        nullable=False
    )

    highest_bid = db.Column(
        db.Numeric(12, 2),
        nullable=True
    )

    highest_bidder_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    start_time = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True
    )

    end_time = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True
    )

    total_extension_seconds = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="upcoming",
        index=True
    )

    category = db.Column(db.String(40), nullable=False, default="Electronics", server_default="Electronics", index=True)
    currency = db.Column(db.String(3), nullable=False, default="INR", server_default="INR")
    image_key = db.Column(db.String(255))

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    deleted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        index=True
    )

    deleted_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    seller = db.relationship(
        "User",
        foreign_keys=[seller_id],
        backref="auctions_created"
    )

    highest_bidder = db.relationship(
        "User",
        foreign_keys=[highest_bidder_id]
    )

    deleted_by = db.relationship(
        "User",
        foreign_keys=[deleted_by_id]
    )

    restored_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    restored_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    permanent_deleted_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
        index=True
    )

    permanent_deleted_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    restored_by = db.relationship(
        "User",
        foreign_keys=[restored_by_id]
    )

    def __repr__(self):
        return f"<Auction {self.title}>"