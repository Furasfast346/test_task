"""Create prices table."""
from alembic import op
import sqlalchemy as sa

revision = "0001_create_prices"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticker", sa.String(length=20), nullable=False),
        sa.Column("price", sa.Numeric(20, 8), nullable=False),
        sa.Column("timestamp", sa.BigInteger(), nullable=False),
    )
    op.create_index("ix_prices_ticker", "prices", ["ticker"])
    op.create_index("ix_prices_timestamp", "prices", ["timestamp"])
    op.create_index("ix_prices_ticker_timestamp", "prices", ["ticker", "timestamp"])


def downgrade():
    op.drop_index("ix_prices_ticker_timestamp", table_name="prices")
    op.drop_index("ix_prices_timestamp", table_name="prices")
    op.drop_index("ix_prices_ticker", table_name="prices")
    op.drop_table("prices")
