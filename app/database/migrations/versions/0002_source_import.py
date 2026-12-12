"""Persist source import metadata without altering existing records."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("episodes", sa.Column("import_data", sa.JSON, nullable=True))


def downgrade():
    with op.batch_alter_table("episodes") as batch:
        batch.drop_column("import_data")
