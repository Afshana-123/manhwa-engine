"""Create the Phase 0 SQLite schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def primary_key():
    return sa.Column("id", sa.Integer, primary_key=True)


def reference(name, table):
    return sa.Column(name, sa.Integer, sa.ForeignKey(f"{table}.id"), nullable=False)


def upgrade():
    op.create_table(
        "projects", primary_key(), sa.Column("name", sa.String(255), nullable=False)
    )
    op.create_table(
        "episodes", primary_key(), reference("project_id", "projects"),
        sa.Column("source", sa.String, nullable=False),
    )
    op.create_index("ix_episodes_project_id", "episodes", ["project_id"])
    op.create_table(
        "production_jobs", primary_key(), reference("episode_id", "episodes"),
        sa.Column("status", sa.String, nullable=False),
    )
    op.create_index("ix_production_jobs_episode_id", "production_jobs", ["episode_id"])

    op.create_table(
        "pipeline_stages", primary_key(), reference("job_id", "production_jobs"),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("checkpoint", sa.JSON, nullable=False),
        sa.UniqueConstraint("job_id", "name"),
    )
    op.create_table(
        "scenes", primary_key(), reference("job_id", "production_jobs"),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("details", sa.JSON, nullable=False),
        sa.UniqueConstraint("job_id", "position"),
    )
    for table in ("audio_assets", "renders"):
        op.create_table(
            table, primary_key(), reference("job_id", "production_jobs"),
            sa.Column("path", sa.String, nullable=False),
            sa.Column("details", sa.JSON, nullable=False),
        )
    for table in ("pipeline_stages", "scenes", "audio_assets", "renders"):
        op.create_index(f"ix_{table}_job_id", table, ["job_id"])


def downgrade():
    for table in (
        "renders", "audio_assets", "scenes", "pipeline_stages",
        "production_jobs", "episodes", "projects",
    ):
        op.drop_table(table)
