"""Phase 7 Agent 工具运行时表。"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006_phase7_agent_runtime"
down_revision = "0005_phase5_context_validation_index"
branch_labels = None
depends_on = None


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
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),  # type: ignore[arg-type]
            server_default=sa.func.now(),
        ),
    ]


def upgrade() -> None:
    """升级数据库。"""

    op.create_table(
        "agent_runs",
        sa.Column("id", uuid_type(), primary_key=True),
        *timestamp_columns(),
        sa.Column(
            "user_id",
            uuid_type(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("mode", sa.String(64), nullable=False, server_default="writer"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("phase", sa.String(32), nullable=False, server_default="preparing"),
        sa.Column("percent", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("input_json", json_payload(), nullable=False, server_default="{}"),
        sa.Column("result_json", json_payload(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_agent_runs_user_id", "agent_runs", ["user_id"])
    op.create_index("ix_agent_runs_project_id", "agent_runs", ["project_id"])
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])
    op.create_index("ix_agent_runs_mode", "agent_runs", ["mode"])

    op.create_table(
        "agent_messages",
        sa.Column("id", uuid_type(), primary_key=True),
        *timestamp_columns(),
        sa.Column(
            "run_id",
            uuid_type(),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("payload_json", json_payload(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_agent_messages_run_id", "agent_messages", ["run_id"])
    op.create_index("ix_agent_messages_role", "agent_messages", ["role"])

    op.create_table(
        "agent_events",
        sa.Column("id", uuid_type(), primary_key=True),
        *timestamp_columns(),
        sa.Column(
            "run_id",
            uuid_type(),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("phase", sa.String(32), nullable=False),
        sa.Column("percent", sa.Integer(), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_agent_events_run_id", "agent_events", ["run_id"])
    op.create_index("ix_agent_events_event_type", "agent_events", ["event_type"])
    op.create_index("ix_agent_events_created_at", "agent_events", ["created_at"])

    op.create_table(
        "tool_calls",
        sa.Column("id", uuid_type(), primary_key=True),
        *timestamp_columns(),
        sa.Column(
            "run_id",
            uuid_type(),
            sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            uuid_type(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "project_id",
            uuid_type(),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("tool_name", sa.String(120), nullable=False),
        sa.Column("tool_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="previewed"),
        sa.Column("arguments_json", json_payload(), nullable=False, server_default="{}"),
        sa.Column("preview_json", json_payload(), nullable=False, server_default="{}"),
        sa.Column("decision_json", json_payload(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_tool_calls_run_id", "tool_calls", ["run_id"])
    op.create_index("ix_tool_calls_user_id", "tool_calls", ["user_id"])
    op.create_index("ix_tool_calls_project_id", "tool_calls", ["project_id"])
    op.create_index("ix_tool_calls_tool_name", "tool_calls", ["tool_name"])
    op.create_index("ix_tool_calls_tool_type", "tool_calls", ["tool_type"])
    op.create_index("ix_tool_calls_status", "tool_calls", ["status"])

    op.create_table(
        "tool_results",
        sa.Column("id", uuid_type(), primary_key=True),
        *timestamp_columns(),
        sa.Column(
            "tool_call_id",
            uuid_type(),
            sa.ForeignKey("tool_calls.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="succeeded"),
        sa.Column("result_json", json_payload(), nullable=False, server_default="{}"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("payload_json", json_payload(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_tool_results_tool_call_id", "tool_results", ["tool_call_id"])
    op.create_index("ix_tool_results_status", "tool_results", ["status"])


def downgrade() -> None:
    """回滚数据库。"""

    for table_name in (
        "tool_results",
        "tool_calls",
        "agent_events",
        "agent_messages",
        "agent_runs",
    ):
        op.drop_table(table_name)
