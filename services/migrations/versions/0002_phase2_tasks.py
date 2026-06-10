"""Phase 2 任务系统 schema。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_phase2_tasks"
down_revision: str | None = "0001_phase1_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def uuid_type() -> sa.types.TypeEngine[object]:
    """返回跨数据库 UUID 类型。"""

    return sa.Uuid(as_uuid=True)  # type: ignore[return-value]


def json_payload() -> sa.types.TypeEngine[object]:
    """返回跨数据库 JSON payload 类型。"""

    return sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def timestamp_columns() -> list[sa.Column[object]]:
    """返回通用时间戳列。"""

    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),  # type: ignore[arg-type]
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),  # type: ignore[arg-type]
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def id_column() -> sa.Column[object]:
    """返回通用 UUID 主键列。"""

    return sa.Column("id", uuid_type(), primary_key=True)


def upgrade() -> None:
    """升级数据库。"""

    op.create_table(
        "generation_batches",
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_generation_batches_project_id"), "generation_batches", ["project_id"])
    op.create_index(op.f("ix_generation_batches_status"), "generation_batches", ["status"])

    op.create_table(
        "generation_jobs",
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "batch_id",
            uuid_type(),
            sa.ForeignKey("generation_batches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("celery_task_id", sa.String(length=255), nullable=True),
        sa.Column("job_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("phase", sa.String(length=32), nullable=False),
        sa.Column("percent", sa.Integer(), nullable=False),
        sa.Column("input_json", json_payload(), nullable=False),
        sa.Column("result_json", json_payload(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_generation_jobs_project_id"), "generation_jobs", ["project_id"])
    op.create_index(op.f("ix_generation_jobs_batch_id"), "generation_jobs", ["batch_id"])
    op.create_index(op.f("ix_generation_jobs_status"), "generation_jobs", ["status"])
    op.create_index(op.f("ix_generation_jobs_created_at"), "generation_jobs", ["created_at"])

    op.create_table(
        "generation_events",
        id_column(),
        sa.Column(
            "job_id",
            uuid_type(),
            sa.ForeignKey("generation_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("phase", sa.String(length=32), nullable=False),
        sa.Column("percent", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_generation_events_job_id"), "generation_events", ["job_id"])
    op.create_index(op.f("ix_generation_events_event_type"), "generation_events", ["event_type"])
    op.create_index(op.f("ix_generation_events_created_at"), "generation_events", ["created_at"])


def downgrade() -> None:
    """回滚数据库。"""

    for table_name in ("generation_events", "generation_jobs", "generation_batches"):
        op.drop_table(table_name)
