"""Track good output quantity per completed print session.

Revision ID: 0007_production_output_quantity
Revises: 0006_production_sessions
"""
from alembic import op

revision = "0007_production_output_quantity"
down_revision = "0006_production_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE production_sessions ADD COLUMN produced_quantity NUMERIC(12,3)"
    )
    op.execute(
        "ALTER TABLE production_sessions ADD CONSTRAINT "
        "ck_production_session_quantity_positive "
        "CHECK (produced_quantity IS NULL OR produced_quantity > 0)"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE production_sessions DROP CONSTRAINT "
        "ck_production_session_quantity_positive"
    )
    op.execute(
        "ALTER TABLE production_sessions DROP COLUMN produced_quantity"
    )
