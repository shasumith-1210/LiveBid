"""buyer and seller roles"""
from alembic import op

revision = "b7d2e4a81c35"
down_revision = "a1f3c9d20b11"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE users SET role = 'seller' WHERE role = 'user' "
               "AND id IN (SELECT seller_id FROM auctions)")
    op.execute("UPDATE users SET role = 'buyer' WHERE role = 'user'")


def downgrade():
    op.execute("UPDATE users SET role = 'user' WHERE role IN ('buyer', 'seller')")
