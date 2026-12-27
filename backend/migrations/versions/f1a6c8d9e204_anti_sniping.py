"""Add anti-sniping auction extensions."""

from alembic import op
import sqlalchemy as sa

revision = "f1a6c8d9e204"
down_revision = "e4f8c2a91d63"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "auctions",
        sa.Column(
            "total_extension_seconds",
            sa.Integer(),
            nullable=False,
            server_default="0"
        )
    )


def downgrade():
    op.drop_column("auctions", "total_extension_seconds")
