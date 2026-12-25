"""Add named, dual-approved evidence shares."""

import sqlalchemy as sa
from alembic import op

revision = "ae11dece5101"
down_revision = "baf810e7c991"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "evidence_shares",
        sa.Column("share_id", sa.Integer(), primary_key=True),
        sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("evidence.evidence_id"), nullable=False),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("agencies.agency_id"), nullable=False),
        sa.Column("destination_id", sa.Integer(), sa.ForeignKey("agencies.agency_id"), nullable=False),
        sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("source_approver_id", sa.Integer(), sa.ForeignKey("users.user_id"), nullable=False),
        sa.Column("destination_approver_id", sa.Integer(), sa.ForeignKey("users.user_id")),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime()),
    )


def downgrade():
    op.drop_table("evidence_shares")
