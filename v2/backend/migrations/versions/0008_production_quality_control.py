"""Record separate quality inspection and controller for print sessions.

Revision ID: 0008_production_quality_control
Revises: 0007_production_output_quantity
"""
from alembic import op

revision = "0008_production_quality_control"
down_revision = "0007_production_output_quantity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE production_quality_inspections (
            id BIGSERIAL PRIMARY KEY,
            production_session_id BIGINT NOT NULL
                REFERENCES production_sessions(id) ON DELETE RESTRICT,
            controller_user_id BIGINT
                REFERENCES users(id) ON DELETE SET NULL,
            accepted_quantity NUMERIC(12,3) NOT NULL,
            rejected_quantity NUMERIC(12,3) NOT NULL,
            note TEXT,
            inspected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_quality_inspection_session UNIQUE (production_session_id),
            CONSTRAINT ck_quality_inspection_quantities CHECK (
                accepted_quantity >= 0 AND rejected_quantity >= 0
                AND accepted_quantity + rejected_quantity > 0
            )
        )
    """)
    op.execute(
        "CREATE INDEX ix_quality_inspections_controller_inspected "
        "ON production_quality_inspections (controller_user_id, inspected_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE production_quality_inspections")
