"""Phase 5 上下文打包、校验与索引 schema。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_phase5_context_validation_index"
down_revision: str | None = "0004_phase4_design_generate"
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


def project_column() -> sa.Column[object]:
    """返回项目外键列。"""

    return sa.Column(
        "project_id",
        uuid_type(),
        sa.ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )


def storage_columns() -> list[sa.Column[object]]:
    """返回对象存储 metadata 列。"""

    return [
        sa.Column("storage_key", sa.String(length=500), nullable=True),  # type: ignore[arg-type]
        sa.Column("content_hash", sa.String(length=128), nullable=True),  # type: ignore[arg-type]
    ]


def create_project_index(table_name: str) -> None:
    """创建项目与时间索引。"""

    op.create_index(op.f(f"ix_{table_name}_project_id"), table_name, ["project_id"])
    op.create_index(op.f(f"ix_{table_name}_created_at"), table_name, ["created_at"])


def upgrade() -> None:
    """升级数据库。"""

    op.create_table(
        "content_guides",
        id_column(),
        project_column(),
        sa.Column("guide_type", sa.String(length=64), nullable=False, server_default="project"),
        sa.Column("title", sa.String(length=180), nullable=False),
        *storage_columns(),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    create_project_index("content_guides")
    op.create_index(op.f("ix_content_guides_guide_type"), "content_guides", ["guide_type"])

    op.create_table(
        "context_packages",
        id_column(),
        sa.Column("context_id", sa.String(length=128), nullable=False),
        project_column(),
        sa.Column("scope_type", sa.String(length=64), nullable=False, server_default="project"),
        sa.Column("target_id", uuid_type(), nullable=True),
        sa.Column(
            "generation_type",
            sa.String(length=64),
            nullable=False,
            server_default="general",
        ),
        sa.Column("source_hash", sa.String(length=128), nullable=False),
        *storage_columns(),
        sa.Column("token_estimate", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="succeeded"),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("context_id", name="uq_context_packages_context_id"),
        sa.UniqueConstraint("project_id", "source_hash", name="uq_context_packages_project_source"),
    )
    create_project_index("context_packages")
    for column in ("scope_type", "target_id", "generation_type", "source_hash", "status"):
        op.create_index(op.f(f"ix_context_packages_{column}"), "context_packages", [column])

    op.create_table(
        "fact_snapshots",
        id_column(),
        project_column(),
        sa.Column("snapshot_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("source_hash", sa.String(length=128), nullable=False),
        sa.Column("fact_count", sa.Integer(), nullable=False, server_default="0"),
        *storage_columns(),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint(
            "project_id",
            "snapshot_version",
            name="uq_fact_snapshots_project_version",
        ),
    )
    create_project_index("fact_snapshots")
    op.create_index(
        op.f("ix_fact_snapshots_snapshot_version"),
        "fact_snapshots",
        ["snapshot_version"],
    )
    op.create_index(op.f("ix_fact_snapshots_source_hash"), "fact_snapshots", ["source_hash"])

    op.create_table(
        "package_histories",
        id_column(),
        sa.Column(
            "context_package_id",
            uuid_type(),
            sa.ForeignKey("context_packages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="succeeded"),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(
        op.f("ix_package_histories_context_package_id"),
        "package_histories",
        ["context_package_id"],
    )
    op.create_index(op.f("ix_package_histories_status"), "package_histories", ["status"])
    op.create_index(op.f("ix_package_histories_created_at"), "package_histories", ["created_at"])

    op.create_table(
        "validation_results",
        id_column(),
        project_column(),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", uuid_type(), nullable=True),
        sa.Column("check_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="info"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    create_project_index("validation_results")
    for column in ("target_type", "target_id", "check_type", "status", "severity"):
        op.create_index(op.f(f"ix_validation_results_{column}"), "validation_results", [column])

    op.create_table(
        "change_detection_records",
        id_column(),
        project_column(),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("source_id", uuid_type(), nullable=True),
        sa.Column("previous_hash", sa.String(length=128), nullable=True),
        sa.Column("current_hash", sa.String(length=128), nullable=False),
        sa.Column("change_type", sa.String(length=64), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    create_project_index("change_detection_records")
    for column in ("source_type", "source_id", "current_hash", "change_type"):
        op.create_index(
            op.f(f"ix_change_detection_records_{column}"),
            "change_detection_records",
            [column],
        )

    op.create_table(
        "index_items",
        id_column(),
        project_column(),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("source_id", uuid_type(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        *storage_columns(),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    create_project_index("index_items")
    for column in ("source_type", "source_id"):
        op.create_index(op.f(f"ix_index_items_{column}"), "index_items", [column])

    op.create_table(
        "chapter_chunks",
        id_column(),
        sa.Column(
            "chapter_id",
            uuid_type(),
            sa.ForeignKey("generated_chapters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False, server_default="1"),
        *storage_columns(),
        sa.Column("token_estimate", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("chapter_id", "chunk_index", name="uq_chapter_chunks_chapter_index"),
    )
    op.create_index(op.f("ix_chapter_chunks_chapter_id"), "chapter_chunks", ["chapter_id"])
    op.create_index(op.f("ix_chapter_chunks_chunk_index"), "chapter_chunks", ["chunk_index"])
    op.create_index(op.f("ix_chapter_chunks_created_at"), "chapter_chunks", ["created_at"])

    op.create_table(
        "embeddings",
        id_column(),
        sa.Column(
            "index_item_id",
            uuid_type(),
            sa.ForeignKey("index_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(length=120), nullable=False),
        sa.Column("model", sa.String(length=180), nullable=False),
        sa.Column("vector_ref", sa.String(length=500), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_embeddings_index_item_id"), "embeddings", ["index_item_id"])
    op.create_index(op.f("ix_embeddings_provider"), "embeddings", ["provider"])
    op.create_index(op.f("ix_embeddings_model"), "embeddings", ["model"])


def downgrade() -> None:
    """回滚数据库。"""

    for table_name in (
        "embeddings",
        "chapter_chunks",
        "index_items",
        "change_detection_records",
        "validation_results",
        "package_histories",
        "fact_snapshots",
        "context_packages",
        "content_guides",
    ):
        op.drop_table(table_name)
