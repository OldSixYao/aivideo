"""Create the initial fashion video data model.

Revision ID: 0001_initial
Revises:
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    uuid = sa.Uuid()
    json_type = sa.JSON()
    now = sa.DateTime(timezone=True)

    op.create_table(
        "products",
        sa.Column("id", uuid, nullable=False),
        sa.Column("sku", sa.String(100), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("category", sa.String(100)),
        sa.Column("description", sa.Text()),
        sa.Column("selling_points", json_type, nullable=False),
        sa.Column("color_name", sa.String(100)),
        sa.Column("material", sa.String(200)),
        sa.Column("price", sa.Numeric(12, 2)),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.Column("updated_at", now, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sku"),
    )
    op.create_table(
        "generation_jobs",
        sa.Column("id", uuid, nullable=False),
        sa.Column("product_id", uuid, nullable=False),
        sa.Column("workflow_version", sa.String(40), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("current_stage", sa.String(40)),
        sa.Column("approved_image_asset_id", uuid),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("estimated_cost", sa.Numeric(12, 4)),
        sa.Column("actual_cost", sa.Numeric(12, 4)),
        sa.Column("error_code", sa.String(40)),
        sa.Column("error_message", sa.Text()),
        sa.Column("lease_until", now),
        sa.Column("created_at", now, nullable=False),
        sa.Column("updated_at", now, nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "assets",
        sa.Column("id", uuid, nullable=False),
        sa.Column("product_id", uuid, nullable=False),
        sa.Column("job_id", uuid),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("path", sa.String(1000), nullable=False),
        sa.Column("sha256", sa.String(64)),
        sa.Column("mime_type", sa.String(100)),
        sa.Column("width", sa.Integer()),
        sa.Column("height", sa.Integer()),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("metadata", json_type, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    if not is_sqlite:
        op.create_foreign_key("fk_generation_jobs_approved_asset", "generation_jobs", "assets", ["approved_image_asset_id"], ["id"], ondelete="SET NULL")
    op.create_index("uq_active_garment_original_per_product", "assets", ["product_id"], unique=True, postgresql_where=sa.text("type = 'GARMENT_ORIGINAL' AND is_active = true"), sqlite_where=sa.text("type = 'GARMENT_ORIGINAL' AND is_active = 1"))

    op.create_table(
        "shots",
        sa.Column("id", uuid, nullable=False),
        sa.Column("job_id", uuid, nullable=False),
        sa.Column("shot_no", sa.Integer(), nullable=False),
        sa.Column("template_version", sa.String(40), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("voice_text", sa.Text()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("provider", sa.String(100)),
        sa.Column("provider_job_id", sa.String(200)),
        sa.Column("output_asset_id", uuid),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("actual_cost", sa.Numeric(12, 4)),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["output_asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("job_id", "shot_no", name="uq_shot_job_number"),
    )
    op.create_table(
        "stage_executions",
        sa.Column("id", uuid, nullable=False),
        sa.Column("job_id", uuid, nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("resource_key", sa.String(200), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(300), nullable=False),
        sa.Column("provider_request_id", sa.String(200)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("started_at", now, nullable=False),
        sa.Column("finished_at", now),
        sa.Column("error_detail", json_type, nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_stage_idempotency_key"),
    )
    op.create_table(
        "job_events",
        sa.Column("id", uuid, nullable=False),
        sa.Column("job_id", uuid, nullable=False),
        sa.Column("from_status", sa.String(30)),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("stage", sa.String(40)),
        sa.Column("reason", sa.String(500)),
        sa.Column("actor", sa.String(50), nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "reviews",
        sa.Column("id", uuid, nullable=False),
        sa.Column("job_id", uuid, nullable=False),
        sa.Column("asset_id", uuid),
        sa.Column("review_type", sa.String(30), nullable=False),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("comment", sa.Text()),
        sa.Column("created_at", now, nullable=False),
        sa.ForeignKeyConstraint(["asset_id"], ["assets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "provider_calls",
        sa.Column("id", uuid, nullable=False),
        sa.Column("job_id", uuid),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("model", sa.String(100)),
        sa.Column("provider_request_id", sa.String(200)),
        sa.Column("request_summary", json_type, nullable=False),
        sa.Column("response_status", sa.Integer()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("cost", sa.Numeric(12, 4)),
        sa.Column("created_at", now, nullable=False),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "provider_profiles",
        sa.Column("id", uuid, nullable=False),
        sa.Column("capability", sa.String(20), nullable=False),
        sa.Column("provider_code", sa.String(100), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("protocol", sa.String(50), nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("base_url", sa.String(500), nullable=False),
        sa.Column("model_name", sa.String(200), nullable=False),
        sa.Column("secret_ref", sa.String(200)),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("config", json_type, nullable=False),
        sa.Column("created_at", now, nullable=False),
        sa.Column("updated_at", now, nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("capability", "display_name", name="uq_provider_profile_name"),
    )
    op.create_index("ix_one_enabled_provider_per_capability", "provider_profiles", ["capability"], unique=True, postgresql_where=sa.text("enabled = true"), sqlite_where=sa.text("enabled = 1"))


def downgrade() -> None:
    is_sqlite = op.get_bind().dialect.name == "sqlite"
    op.drop_index("ix_one_enabled_provider_per_capability", table_name="provider_profiles")
    op.drop_table("provider_profiles")
    op.drop_table("provider_calls")
    op.drop_table("reviews")
    op.drop_table("job_events")
    op.drop_table("stage_executions")
    op.drop_table("shots")
    op.drop_index("uq_active_garment_original_per_product", table_name="assets")
    if not is_sqlite:
        op.drop_constraint("fk_generation_jobs_approved_asset", "generation_jobs", type_="foreignkey")
    op.drop_table("assets")
    op.drop_table("generation_jobs")
    op.drop_table("products")
