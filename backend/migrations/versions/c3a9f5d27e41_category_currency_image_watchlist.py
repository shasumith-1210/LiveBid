"""category, currency, image and watchlist"""
from alembic import op
import sqlalchemy as sa

revision = "c3a9f5d27e41"
down_revision = "b7d2e4a81c35"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("auctions", sa.Column("category", sa.String(40), nullable=False, server_default="Electronics"))
    op.add_column("auctions", sa.Column("currency", sa.String(3), nullable=False, server_default="INR"))
    op.add_column("auctions", sa.Column("image_key", sa.String(255)))
    op.create_index("ix_auctions_category", "auctions", ["category"])
    op.create_table(
        "watchlist_items",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("auction_id", sa.Integer(), sa.ForeignKey("auctions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    op.drop_table("watchlist_items")
    op.drop_index("ix_auctions_category", "auctions")
    for column in ("image_key", "currency", "category"):
        op.drop_column("auctions", column)
