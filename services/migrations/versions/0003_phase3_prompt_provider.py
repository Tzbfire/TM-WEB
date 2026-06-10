"""Phase 3 Prompt、Provider 与用量 schema。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_phase3_prompt_provider"
down_revision: str | None = "0002_phase2_tasks"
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

    op.add_column(
        "ai_providers",
        sa.Column("provider_type", sa.String(length=64), nullable=False, server_default="fake"),
    )
    op.add_column(
        "ai_providers",
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
    )
    op.add_column(
        "ai_providers",
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index(op.f("ix_ai_providers_provider_type"), "ai_providers", ["provider_type"])
    op.create_index(op.f("ix_ai_providers_status"), "ai_providers", ["status"])

    op.add_column("ai_models", sa.Column("context_window", sa.Integer(), nullable=True))
    op.add_column("ai_models", sa.Column("max_output_tokens", sa.Integer(), nullable=True))
    op.add_column(
        "ai_models",
        sa.Column("supports_streaming", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "ai_models",
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "ai_models",
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index(op.f("ix_ai_models_provider_id"), "ai_models", ["provider_id"])

    with op.batch_alter_table("ai_api_keys") as batch_op:
        batch_op.add_column(
            sa.Column(
                "project_id",
                uuid_type(),
                sa.ForeignKey(
                    "projects.id",
                    ondelete="CASCADE",
                    name="fk_ai_api_keys_project_id_projects",
                ),
                nullable=True,
            )
        )
        batch_op.add_column(
            sa.Column("masked_key", sa.String(length=120), nullable=False, server_default="****")
        )
        batch_op.add_column(sa.Column("secret_ref", sa.String(length=500), nullable=True))
        batch_op.add_column(
            sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True)
        )
    op.create_index(op.f("ix_ai_api_keys_provider_id"), "ai_api_keys", ["provider_id"])
    op.create_index(op.f("ix_ai_api_keys_project_id"), "ai_api_keys", ["project_id"])
    op.create_index(op.f("ix_ai_api_keys_key_fingerprint"), "ai_api_keys", ["key_fingerprint"])
    op.create_index(op.f("ix_ai_api_keys_status"), "ai_api_keys", ["status"])

    op.create_table(
        "ai_key_health",
        id_column(),
        sa.Column(
            "provider_id",
            uuid_type(),
            sa.ForeignKey("ai_providers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "model_id",
            uuid_type(),
            sa.ForeignKey("ai_models.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "api_key_id",
            uuid_type(),
            sa.ForeignKey("ai_api_keys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_ai_key_health_provider_id"), "ai_key_health", ["provider_id"])
    op.create_index(op.f("ix_ai_key_health_model_id"), "ai_key_health", ["model_id"])
    op.create_index(op.f("ix_ai_key_health_api_key_id"), "ai_key_health", ["api_key_id"])
    op.create_index(op.f("ix_ai_key_health_status"), "ai_key_health", ["status"])

    op.create_table(
        "usage_records",
        id_column(),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "provider_id",
            uuid_type(),
            sa.ForeignKey("ai_providers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "model_id",
            uuid_type(),
            sa.ForeignKey("ai_models.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("purpose", sa.String(length=64), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    for column in ("user_id", "project_id", "provider_id", "model_id", "status", "purpose"):
        op.create_index(op.f(f"ix_usage_records_{column}"), "usage_records", [column])

    op.create_table(
        "prompt_test_runs",
        id_column(),
        sa.Column(
            "template_id",
            uuid_type(),
            sa.ForeignKey("prompt_templates.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "version_id",
            uuid_type(),
            sa.ForeignKey("prompt_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id", uuid_type(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "provider_id",
            uuid_type(),
            sa.ForeignKey("ai_providers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "model_id",
            uuid_type(),
            sa.ForeignKey("ai_models.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("input_json", json_payload(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    for column in (
        "template_id",
        "version_id",
        "user_id",
        "project_id",
        "provider_id",
        "model_id",
        "status",
    ):
        op.create_index(op.f(f"ix_prompt_test_runs_{column}"), "prompt_test_runs", [column])

    op.create_table(
        "prompt_test_results",
        id_column(),
        sa.Column(
            "run_id",
            uuid_type(),
            sa.ForeignKey("prompt_test_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("output_text", sa.Text(), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False),
        *timestamp_columns(),
    )
    op.create_index(op.f("ix_prompt_test_results_run_id"), "prompt_test_results", ["run_id"])
    op.create_index(op.f("ix_prompt_versions_template_id"), "prompt_versions", ["template_id"])


def downgrade() -> None:
    """回滚数据库。"""

    op.drop_table("prompt_test_results")
    op.drop_table("prompt_test_runs")
    op.drop_table("usage_records")
    op.drop_table("ai_key_health")
    op.drop_index(op.f("ix_prompt_versions_template_id"), table_name="prompt_versions")
    for index_name in (
        "ix_ai_api_keys_status",
        "ix_ai_api_keys_key_fingerprint",
        "ix_ai_api_keys_project_id",
        "ix_ai_api_keys_provider_id",
    ):
        op.drop_index(op.f(index_name), table_name="ai_api_keys")
    with op.batch_alter_table("ai_api_keys") as batch_op:
        batch_op.drop_column("last_used_at")
        batch_op.drop_column("secret_ref")
        batch_op.drop_column("masked_key")
        batch_op.drop_column("project_id")
    op.drop_index(op.f("ix_ai_models_provider_id"), table_name="ai_models")
    for column in (
        "is_enabled",
        "is_default",
        "supports_streaming",
        "max_output_tokens",
        "context_window",
    ):
        op.drop_column("ai_models", column)
    op.drop_index(op.f("ix_ai_providers_status"), table_name="ai_providers")
    op.drop_index(op.f("ix_ai_providers_provider_type"), table_name="ai_providers")
    op.drop_column("ai_providers", "is_enabled")
    op.drop_column("ai_providers", "status")
    op.drop_column("ai_providers", "provider_type")
