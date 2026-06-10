"""Phase 1 初始 schema。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_phase1_initial"
down_revision: str | None = None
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


def project_entity_table(table_name: str) -> None:
    """创建项目作用域实体表。"""

    op.create_table(
        table_name,
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f(f"ix_{table_name}_project_id"), table_name, ["project_id"])


def upgrade() -> None:
    """升级数据库。"""

    op.create_table(
        "users",
        id_column(),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "user_profiles",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "sessions",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.UniqueConstraint("token_hash", name=op.f("uq_sessions_token_hash")),
    )
    op.create_index(op.f("ix_sessions_user_id"), "sessions", ["user_id"])

    op.create_table(
        "refresh_tokens",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("token_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        *timestamp_columns(),
        sa.UniqueConstraint("token_hash", name=op.f("uq_refresh_tokens_token_hash")),
    )
    op.create_index(op.f("ix_refresh_tokens_user_id"), "refresh_tokens", ["user_id"])

    op.create_table(
        "projects",
        id_column(),
        sa.Column(
            "owner_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_projects_owner_id"), "projects", ["owner_id"])

    op.create_table(
        "project_members",
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("role", sa.String(length=32), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_members_project_user"),
    )
    op.create_index(op.f("ix_project_members_project_id"), "project_members", ["project_id"])
    op.create_index(op.f("ix_project_members_user_id"), "project_members", ["user_id"])

    op.create_table(
        "user_settings",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "project_settings",
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("project_id"),
    )

    for table_name in (
        "world_rules",
        "characters",
        "factions",
        "locations",
        "plot_rules",
        "creative_materials",
        "module_categories",
    ):
        project_entity_table(table_name)

    op.create_table(
        "generated_artifacts",
        id_column(),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        sa.Column("artifact_type", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=True),
        sa.Column("content_hash", sa.String(length=128), nullable=True),
        *timestamp_columns(),
    )
    op.create_index(
        op.f("ix_generated_artifacts_project_id"), "generated_artifacts", ["project_id"]
    )
    op.create_index(
        op.f("ix_generated_artifacts_artifact_type"), "generated_artifacts", ["artifact_type"]
    )

    op.create_table(
        "ai_providers",
        id_column(),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("name", name=op.f("uq_ai_providers_name")),
    )
    op.create_index(op.f("ix_ai_providers_slug"), "ai_providers", ["slug"], unique=True)

    op.create_table(
        "ai_models",
        id_column(),
        sa.Column(
            "provider_id",
            uuid_type(),
            sa.ForeignKey("ai_providers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("model_name", sa.String(length=180), nullable=False),
        sa.Column("display_name", sa.String(length=180), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("provider_id", "model_name", name="uq_ai_models_provider_model"),
    )

    op.create_table(
        "ai_api_keys",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "provider_id",
            uuid_type(),
            sa.ForeignKey("ai_providers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("key_fingerprint", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_ai_api_keys_user_id"), "ai_api_keys", ["user_id"])

    op.create_table(
        "prompt_categories",
        id_column(),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_prompt_categories_slug"), "prompt_categories", ["slug"], unique=True)

    op.create_table(
        "prompt_templates",
        id_column(),
        sa.Column(
            "category_id",
            uuid_type(),
            sa.ForeignKey("prompt_categories.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_prompt_templates_slug"), "prompt_templates", ["slug"], unique=True)

    op.create_table(
        "prompt_versions",
        id_column(),
        sa.Column(
            "template_id",
            uuid_type(),
            sa.ForeignKey("prompt_templates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
        sa.UniqueConstraint("template_id", "version", name="uq_prompt_versions_template_version"),
    )

    op.create_table(
        "skills",
        id_column(),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_skills_slug"), "skills", ["slug"], unique=True)

    op.create_table(
        "import_dry_run_reports",
        id_column(),
        sa.Column("source_path", sa.String(length=1000), nullable=False),
        sa.Column("project_count", sa.Integer(), nullable=False),
        sa.Column("file_count", sa.Integer(), nullable=False),
        sa.Column("recognized_entity_count", sa.Integer(), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )


def downgrade() -> None:
    """回滚数据库。"""

    for table_name in (
        "import_dry_run_reports",
        "skills",
        "prompt_versions",
        "prompt_templates",
        "prompt_categories",
        "ai_api_keys",
        "ai_models",
        "ai_providers",
        "generated_artifacts",
        "module_categories",
        "creative_materials",
        "plot_rules",
        "locations",
        "factions",
        "characters",
        "world_rules",
        "project_settings",
        "user_settings",
        "project_members",
        "projects",
        "refresh_tokens",
        "sessions",
        "user_profiles",
        "users",
    ):
        op.drop_table(table_name)
