"""Colours that match the new design

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23
"""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE children DROP CONSTRAINT children_colour_check")
    op.execute("""
        UPDATE children SET colour = CASE colour
            WHEN 'blue' THEN 'rose'
            WHEN 'green' THEN 'apricot'
            WHEN 'orange' THEN 'midnight'
            WHEN 'pink' THEN 'berry'
            WHEN 'teal' THEN 'blush'
            ELSE 'plum'
        END
    """)
    op.execute("ALTER TABLE children ALTER COLUMN colour SET DEFAULT 'plum'")
    op.execute("""
        ALTER TABLE children ADD CONSTRAINT children_colour_check
        CHECK (colour IN ('plum', 'rose', 'apricot', 'midnight', 'berry', 'blush'))
    """)


def downgrade():
    # Deliberately does nothing, so a downgrade can never delete the planner's data
    pass
