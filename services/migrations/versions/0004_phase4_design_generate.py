"""Phase 4 Design 与 Generate 业务 schema。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004_phase4_design_generate"
down_revision: str | None = "0003_phase3_prompt_provider"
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


def generated_columns() -> list[sa.Column[object]]:
    """返回生成内容 metadata 通用列。"""

    return [
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=180), nullable=False),  # type: ignore[arg-type]
        sa.Column(
            "status",
            sa.String(length=32),  # type: ignore[arg-type]
            nullable=False,
            server_default="draft",
        ),
        sa.Column("storage_key", sa.String(length=500), nullable=True),  # type: ignore[arg-type]
        sa.Column("content_hash", sa.String(length=128), nullable=True),  # type: ignore[arg-type]
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    ]


def create_generated_indexes(table_name: str) -> None:
    """创建生成内容通用索引。"""

    op.create_index(op.f(f"ix_{table_name}_project_id"), table_name, ["project_id"])
    op.create_index(op.f(f"ix_{table_name}_status"), table_name, ["status"])
    op.create_index(op.f(f"ix_{table_name}_created_at"), table_name, ["created_at"])


def upgrade() -> None:
    """升级数据库。"""

    op.create_table("outlines", *generated_columns())
    create_generated_indexes("outlines")

    op.create_table(
        "volume_designs",
        *generated_columns(),
        sa.Column(
            "outline_id",
            uuid_type(),
            sa.ForeignKey("outlines.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("volume_index", sa.Integer(), nullable=False, server_default="1"),
    )
    create_generated_indexes("volume_designs")
    op.create_index(op.f("ix_volume_designs_outline_id"), "volume_designs", ["outline_id"])
    op.create_index(op.f("ix_volume_designs_volume_index"), "volume_designs", ["volume_index"])

    op.create_table(
        "chapter_plans",
        *generated_columns(),
        sa.Column(
            "volume_id",
            uuid_type(),
            sa.ForeignKey("volume_designs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("chapter_index", sa.Integer(), nullable=False, server_default="1"),
    )
    create_generated_indexes("chapter_plans")
    op.create_index(op.f("ix_chapter_plans_volume_id"), "chapter_plans", ["volume_id"])
    op.create_index(op.f("ix_chapter_plans_chapter_index"), "chapter_plans", ["chapter_index"])

    op.create_table(
        "blueprints",
        *generated_columns(),
        sa.Column("blueprint_type", sa.String(length=64), nullable=False, server_default="short"),
    )
    create_generated_indexes("blueprints")
    op.create_index(op.f("ix_blueprints_blueprint_type"), "blueprints", ["blueprint_type"])

    op.create_table(
        "generated_chapters",
        *generated_columns(),
        sa.Column(
            "chapter_plan_id",
            uuid_type(),
            sa.ForeignKey("chapter_plans.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("chapter_index", sa.Integer(), nullable=False, server_default="1"),
    )
    create_generated_indexes("generated_chapters")
    op.create_index(
        op.f("ix_generated_chapters_chapter_plan_id"),
        "generated_chapters",
        ["chapter_plan_id"],
    )
    op.create_index(
        op.f("ix_generated_chapters_chapter_index"),
        "generated_chapters",
        ["chapter_index"],
    )

    op.create_table(
        "chapter_versions",
        id_column(),
        sa.Column(
            "chapter_id",
            uuid_type(),
            sa.ForeignKey("generated_chapters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column("content_hash", sa.String(length=128), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint(
            "chapter_id",
            "version_number",
            name="uq_chapter_versions_chapter_version",
        ),
    )
    op.create_index(op.f("ix_chapter_versions_chapter_id"), "chapter_versions", ["chapter_id"])
    op.create_index(op.f("ix_chapter_versions_created_at"), "chapter_versions", ["created_at"])


def downgrade() -> None:
    """回滚数据库。"""

    for table_name in (
        "chapter_versions",
        "generated_chapters",
        "blueprints",
        "chapter_plans",
        "volume_designs",
        "outlines",
    ):
        op.drop_table(table_name)
