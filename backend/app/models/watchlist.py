from datetime import datetime, timezone

from ..extensions import db


class WatchlistItem(db.Model):
    __tablename__ = "watchlist_items"

    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    auction_id = db.Column(db.Integer, db.ForeignKey("auctions.id", ondelete="CASCADE"), primary_key=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
