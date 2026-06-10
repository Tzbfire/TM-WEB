"""领域数据库模型。"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid

from tm_domain.database import Base

JsonPayload = JSON().with_variant(JSONB(), "postgresql")


class TimestampMixin:
    """创建和更新时间字段。"""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class UuidMixin:
    """UUID 主键字段。"""

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


class User(UuidMixin, TimestampMixin, Base):
    """用户。"""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")

    profile: Mapped["UserProfile | None"] = relationship(back_populates="user", uselist=False)
    projects: Mapped[list["Project"]] = relationship(back_populates="owner")


class UserProfile(UuidMixin, TimestampMixin, Base):
    """用户资料。"""

    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)

    user: Mapped[User] = relationship(back_populates="profile")


class SessionToken(UuidMixin, TimestampMixin, Base):
    """登录会话。"""

    __tablename__ = "sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RefreshToken(UuidMixin, TimestampMixin, Base):
    """刷新令牌。"""

    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Project(UuidMixin, TimestampMixin, Base):
    """项目。"""

    __tablename__ = "projects"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)

    owner: Mapped[User] = relationship(back_populates="projects")
    members: Mapped[list["ProjectMember"]] = relationship(back_populates="project")


class ProjectMember(UuidMixin, TimestampMixin, Base):
    """项目成员。"""

    __tablename__ = "project_members"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_members_project_user"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(32), default="owner")

    project: Mapped[Project] = relationship(back_populates="members")


class UserSetting(UuidMixin, TimestampMixin, Base):
    """用户设置。"""

    __tablename__ = "user_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ProjectSetting(UuidMixin, TimestampMixin, Base):
    """项目设置。"""

    __tablename__ = "project_settings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), unique=True
    )
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ProjectEntityMixin(UuidMixin, TimestampMixin):
    """项目作用域实体字段。"""

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class WorldRule(ProjectEntityMixin, Base):
    """世界规则。"""

    __tablename__ = "world_rules"


class Character(ProjectEntityMixin, Base):
    """角色。"""

    __tablename__ = "characters"


class Faction(ProjectEntityMixin, Base):
    """势力。"""

    __tablename__ = "factions"


class Location(ProjectEntityMixin, Base):
    """地点。"""

    __tablename__ = "locations"


class PlotRule(ProjectEntityMixin, Base):
    """剧情规则。"""

    __tablename__ = "plot_rules"


class CreativeMaterial(ProjectEntityMixin, Base):
    """创作素材。"""

    __tablename__ = "creative_materials"


class ModuleCategory(ProjectEntityMixin, Base):
    """模块分类。"""

    __tablename__ = "module_categories"


class GeneratedArtifact(ProjectEntityMixin, Base):
    """生成类实体轻量模型。"""

    __tablename__ = "generated_artifacts"

    artifact_type: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)


class GeneratedContentMixin(UuidMixin, TimestampMixin):
    """生成内容 metadata 通用字段。"""

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class Outline(GeneratedContentMixin, Base):
    """项目大纲 metadata。"""

    __tablename__ = "outlines"


class VolumeDesign(GeneratedContentMixin, Base):
    """分卷设计 metadata。"""

    __tablename__ = "volume_designs"

    outline_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("outlines.id", ondelete="SET NULL"), nullable=True, index=True
    )
    volume_index: Mapped[int] = mapped_column(Integer, default=1, index=True)


class ChapterPlan(GeneratedContentMixin, Base):
    """章节规划 metadata。"""

    __tablename__ = "chapter_plans"

    volume_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("volume_designs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chapter_index: Mapped[int] = mapped_column(Integer, default=1, index=True)


class Blueprint(GeneratedContentMixin, Base):
    """蓝图 metadata。"""

    __tablename__ = "blueprints"

    blueprint_type: Mapped[str] = mapped_column(String(64), default="short", index=True)


class GeneratedChapter(GeneratedContentMixin, Base):
    """生成章节 metadata。"""

    __tablename__ = "generated_chapters"

    chapter_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chapter_plans.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chapter_index: Mapped[int] = mapped_column(Integer, default=1, index=True)


class ChapterVersion(UuidMixin, TimestampMixin, Base):
    """章节版本 metadata。"""

    __tablename__ = "chapter_versions"
    __table_args__ = (
        UniqueConstraint(
            "chapter_id",
            "version_number",
            name="uq_chapter_versions_chapter_version",
        ),
    )

    chapter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generated_chapters.id", ondelete="CASCADE"), index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ContentGuide(UuidMixin, TimestampMixin, Base):
    """项目上下文指南 metadata。"""

    __tablename__ = "content_guides"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    guide_type: Mapped[str] = mapped_column(String(64), default="project", index=True)
    title: Mapped[str] = mapped_column(String(180))
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ContextPackage(UuidMixin, TimestampMixin, Base):
    """上下文包 metadata。"""

    __tablename__ = "context_packages"
    __table_args__ = (
        UniqueConstraint("project_id", "source_hash", name="uq_context_packages_project_source"),
    )

    context_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    scope_type: Mapped[str] = mapped_column(String(64), default="project", index=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    generation_type: Mapped[str] = mapped_column(String(64), default="general", index=True)
    source_hash: Mapped[str] = mapped_column(String(128), index=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    token_estimate: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class FactSnapshot(UuidMixin, TimestampMixin, Base):
    """事实快照版本 metadata。"""

    __tablename__ = "fact_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "snapshot_version",
            name="uq_fact_snapshots_project_version",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    snapshot_version: Mapped[int] = mapped_column(Integer, default=1, index=True)
    source_hash: Mapped[str] = mapped_column(String(128), index=True)
    fact_count: Mapped[int] = mapped_column(Integer, default=0)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class PackageHistory(UuidMixin, TimestampMixin, Base):
    """上下文打包历史。"""

    __tablename__ = "package_histories"

    context_package_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("context_packages.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="succeeded", index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ValidationResult(UuidMixin, TimestampMixin, Base):
    """生成门控与校验结果。"""

    __tablename__ = "validation_results"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    target_type: Mapped[str] = mapped_column(String(64), index=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    check_type: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    severity: Mapped[str] = mapped_column(String(32), default="info", index=True)
    message: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ChangeDetectionRecord(UuidMixin, TimestampMixin, Base):
    """变更检测记录。"""

    __tablename__ = "change_detection_records"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    source_type: Mapped[str] = mapped_column(String(64), index=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    previous_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    current_hash: Mapped[str] = mapped_column(String(128), index=True)
    change_type: Mapped[str] = mapped_column(String(64), index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class IndexItem(UuidMixin, TimestampMixin, Base):
    """可检索索引项 metadata。"""

    __tablename__ = "index_items"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    source_type: Mapped[str] = mapped_column(String(64), index=True)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ChapterChunk(UuidMixin, TimestampMixin, Base):
    """章节 chunk metadata。"""

    __tablename__ = "chapter_chunks"
    __table_args__ = (
        UniqueConstraint("chapter_id", "chunk_index", name="uq_chapter_chunks_chapter_index"),
    )

    chapter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generated_chapters.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=1, index=True)
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    token_estimate: Mapped[int] = mapped_column(Integer, default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class Embedding(UuidMixin, TimestampMixin, Base):
    """Embedding 引用 metadata。"""

    __tablename__ = "embeddings"

    index_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("index_items.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(120), index=True)
    model: Mapped[str] = mapped_column(String(180), index=True)
    vector_ref: Mapped[str] = mapped_column(String(500))
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AiProvider(UuidMixin, TimestampMixin, Base):
    """AI Provider 元数据。"""

    __tablename__ = "ai_providers"

    name: Mapped[str] = mapped_column(String(120), unique=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    provider_type: Mapped[str] = mapped_column(String(64), default="fake", index=True)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    is_enabled: Mapped[bool] = mapped_column(default=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AiModel(UuidMixin, TimestampMixin, Base):
    """AI 模型元数据。"""

    __tablename__ = "ai_models"
    __table_args__ = (
        UniqueConstraint("provider_id", "model_name", name="uq_ai_models_provider_model"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="CASCADE"), index=True
    )
    model_name: Mapped[str] = mapped_column(String(180))
    display_name: Mapped[str] = mapped_column(String(180))
    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    supports_streaming: Mapped[bool] = mapped_column(default=True)
    is_default: Mapped[bool] = mapped_column(default=False)
    is_enabled: Mapped[bool] = mapped_column(default=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AiApiKey(UuidMixin, TimestampMixin, Base):
    """AI API key 元数据，不保存明文密钥。"""

    __tablename__ = "ai_api_keys"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    key_fingerprint: Mapped[str] = mapped_column(String(128), index=True)
    masked_key: Mapped[str] = mapped_column(String(120))
    secret_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiKeyHealth(UuidMixin, TimestampMixin, Base):
    """AI API key 健康检查记录。"""

    __tablename__ = "ai_key_health"

    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="CASCADE"), index=True
    )
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True, index=True
    )
    api_key_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_api_keys.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="unknown", index=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class UsageRecord(UuidMixin, TimestampMixin, Base):
    """AI 调用用量记录。"""

    __tablename__ = "usage_records"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True, index=True
    )
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="succeeded", index=True)
    purpose: Mapped[str] = mapped_column(String(64), default="prompt_test", index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class PromptCategory(UuidMixin, TimestampMixin, Base):
    """Prompt 分类。"""

    __tablename__ = "prompt_categories"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class PromptTemplate(UuidMixin, TimestampMixin, Base):
    """Prompt 模板。"""

    __tablename__ = "prompt_templates"

    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prompt_categories.id", ondelete="CASCADE")
    )
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_builtin: Mapped[bool] = mapped_column(default=False)


class PromptVersion(UuidMixin, TimestampMixin, Base):
    """Prompt 模板版本。"""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        UniqueConstraint("template_id", "version", name="uq_prompt_versions_template_version"),
    )

    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prompt_templates.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[str] = mapped_column(String(64))
    content: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class PromptTestRun(UuidMixin, TimestampMixin, Base):
    """Prompt 测试运行。"""

    __tablename__ = "prompt_test_runs"

    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prompt_templates.id", ondelete="CASCADE"), index=True
    )
    version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("prompt_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    provider_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_models.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    input_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class PromptTestResult(UuidMixin, TimestampMixin, Base):
    """Prompt 测试结果。"""

    __tablename__ = "prompt_test_results"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("prompt_test_runs.id", ondelete="CASCADE"), index=True
    )
    output_text: Mapped[str] = mapped_column(Text)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class Skill(UuidMixin, TimestampMixin, Base):
    """内置 Skill 元数据。"""

    __tablename__ = "skills"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AgentRun(UuidMixin, TimestampMixin, Base):
    """Agent 服务端运行记录。"""

    __tablename__ = "agent_runs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(180))
    mode: Mapped[str] = mapped_column(String(64), default="writer", index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    phase: Mapped[str] = mapped_column(String(32), default="preparing")
    percent: Mapped[int] = mapped_column(Integer, default=0)
    input_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JsonPayload, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AgentMessage(UuidMixin, TimestampMixin, Base):
    """Agent 对话消息。"""

    __tablename__ = "agent_messages"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(32), index=True)
    content: Mapped[str] = mapped_column(Text)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class AgentEvent(UuidMixin, TimestampMixin, Base):
    """Agent 事件审计记录。"""

    __tablename__ = "agent_events"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    phase: Mapped[str] = mapped_column(String(32))
    percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ToolCall(UuidMixin, TimestampMixin, Base):
    """Agent 工具调用审计记录。"""

    __tablename__ = "tool_calls"

    run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    tool_name: Mapped[str] = mapped_column(String(120), index=True)
    tool_type: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(32), default="previewed", index=True)
    arguments_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    preview_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    decision_json: Mapped[dict[str, Any] | None] = mapped_column(JsonPayload, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ToolResult(UuidMixin, TimestampMixin, Base):
    """Agent 工具执行结果。"""

    __tablename__ = "tool_results"

    tool_call_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tool_calls.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="succeeded", index=True)
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class GenerationBatch(UuidMixin, TimestampMixin, Base):
    """生成任务批次。"""

    __tablename__ = "generation_batches"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class GenerationJob(UuidMixin, TimestampMixin, Base):
    """后台生成任务。"""

    __tablename__ = "generation_jobs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("generation_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    job_type: Mapped[str] = mapped_column(String(64), default="demo_generation")
    title: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    phase: Mapped[str] = mapped_column(String(32), default="preparing")
    percent: Mapped[int] = mapped_column(Integer, default=0)
    input_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JsonPayload, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class GenerationEvent(UuidMixin, TimestampMixin, Base):
    """生成任务事件。"""

    __tablename__ = "generation_events"

    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("generation_jobs.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    phase: Mapped[str] = mapped_column(String(32))
    percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)


class ImportDryRunReport(UuidMixin, TimestampMixin, Base):
    """旧 Storage dry-run 报告。"""

    __tablename__ = "import_dry_run_reports"

    source_path: Mapped[str] = mapped_column(String(1000))
    project_count: Mapped[int] = mapped_column(default=0)
    file_count: Mapped[int] = mapped_column(default=0)
    recognized_entity_count: Mapped[int] = mapped_column(default=0)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, default=dict)
