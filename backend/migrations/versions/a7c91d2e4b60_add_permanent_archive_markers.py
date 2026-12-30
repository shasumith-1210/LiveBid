"""Add permanent archive markers for auctions and bids.

Revision ID: a7c91d2e4b60
Revises: f1aeeb04828d
"""
from alembic import op
import sqlalchemy as sa

revision = "a7c91d2e4b60"
down_revision = "f1aeeb04828d"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("auctions", sa.Column(
        "permanent_deleted_at", sa.DateTime(timezone=True), nullable=True
    ))
    op.add_column("auctions", sa.Column(
        "permanent_deleted_by_id", sa.Integer(), nullable=True
    ))
    op.create_index(
        "ix_auctions_permanent_deleted_at",
        "auctions", ["permanent_deleted_at"]
    )
    op.create_foreign_key(
        "fk_auctions_permanent_deleted_by_id_users",
        "auctions", "users",
        ["permanent_deleted_by_id"], ["id"]
    )

    op.add_column("bids", sa.Column(
        "permanent_deleted_at", sa.DateTime(timezone=True), nullable=True
    ))
    op.add_column("bids", sa.Column(
        "permanent_deleted_by_id", sa.Integer(), nullable=True
    ))
    op.create_index(
        "ix_bids_permanent_deleted_at",
        "bids", ["permanent_deleted_at"]
    )
    op.create_foreign_key(
        "fk_bids_permanent_deleted_by_id_users",
        "bids", "users",
        ["permanent_deleted_by_id"], ["id"]
    )


def downgrade():
    op.drop_constraint(
        "fk_bids_permanent_deleted_by_id_users", "bids", type_="foreignkey"
    )
    op.drop_index("ix_bids_permanent_deleted_at", table_name="bids")
    op.drop_column("bids", "permanent_deleted_by_id")
    op.drop_column("bids", "permanent_deleted_at")

    op.drop_constraint(
        "fk_auctions_permanent_deleted_by_id_users",
        "auctions", type_="foreignkey"
    )
    op.drop_index("ix_auctions_permanent_deleted_at", table_name="auctions")
    op.drop_column("auctions", "permanent_deleted_by_id")
    op.drop_column("auctions", "permanent_deleted_at")
