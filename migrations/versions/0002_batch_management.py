"""Add batch lifecycle and job membership."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0002_batch_management"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "generation_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    batch_id = sa.Column(
        "batch_id",
        sa.Uuid(),
        sa.ForeignKey("generation_batches.id", name="fk_generation_jobs_batch", ondelete="SET NULL"),
        nullable=True,
    )
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("generation_jobs", recreate="always") as batch_op:
            batch_op.add_column(batch_id)
    else:
        op.add_column("generation_jobs", batch_id)


def downgrade() -> None:
    with op.batch_alter_table("generation_jobs") as batch_op:
        batch_op.drop_column("batch_id")
    op.drop_table("generation_batches")
