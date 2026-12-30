"""Remove experimental bid deletion fields.

Revision ID: b8d2e6f410c9
Revises: a7c91d2e4b60
"""
from alembic import op
import sqlalchemy as sa

revision = "b8d2e6f410c9"
down_revision = "a7c91d2e4b60"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("bids") as batch_op:
        batch_op.drop_constraint(
            "fk_bids_permanent_deleted_by_id_users",
            type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_bids_restored_by_id_users",
            type_="foreignkey"
        )
        batch_op.drop_constraint(
            "fk_bids_deleted_by_id_users",
            type_="foreignkey"
        )
        batch_op.drop_index("ix_bids_permanent_deleted_at")
        batch_op.drop_index("ix_bids_deleted_at")
        batch_op.drop_column("permanent_deleted_by_id")
        batch_op.drop_column("permanent_deleted_at")
        batch_op.drop_column("restored_by_id")
        batch_op.drop_column("restored_at")
        batch_op.drop_column("deleted_by_id")
        batch_op.drop_column("deleted_at")


def downgrade():
    with op.batch_alter_table("bids") as batch_op:
        batch_op.add_column(
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("deleted_by_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("restored_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("restored_by_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("permanent_deleted_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("permanent_deleted_by_id", sa.Integer(), nullable=True)
        )
        batch_op.create_index("ix_bids_deleted_at", ["deleted_at"])
        batch_op.create_index(
            "ix_bids_permanent_deleted_at", ["permanent_deleted_at"]
        )
        batch_op.create_foreign_key(
            "fk_bids_deleted_by_id_users", "users",
            ["deleted_by_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_bids_restored_by_id_users", "users",
            ["restored_by_id"], ["id"]
        )
        batch_op.create_foreign_key(
            "fk_bids_permanent_deleted_by_id_users", "users",
            ["permanent_deleted_by_id"], ["id"]
        )
