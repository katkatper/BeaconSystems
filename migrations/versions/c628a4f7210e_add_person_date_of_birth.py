"""Add optional date of birth to person profiles."""

import sqlalchemy as sa
from alembic import op

revision = "c628a4f7210e"
down_revision = "ae11dece5101"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("persons", sa.Column("date_of_birth", sa.Date(), nullable=True))


def downgrade():
    op.drop_column("persons", "date_of_birth")
