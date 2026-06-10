"""领域层 Pydantic schema。"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """创建用户请求。"""

    email: str
    display_name: str = Field(min_length=1, max_length=120)


class UserRead(BaseModel):
    """用户响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    status: str


class ProjectCreate(BaseModel):
    """创建项目请求。"""

    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class ProjectRead(BaseModel):
    """项目响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    description: str | None
    status: str
    payload_json: dict[str, Any]


class DesignEntityCreate(BaseModel):
    """创建设计实体请求。"""

    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class DesignEntityUpdate(BaseModel):
    """更新设计实体请求。"""

    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] | None = None


class DesignEntityRead(BaseModel):
    """设计实体响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    description: str | None
    payload_json: dict[str, Any]


class PromptSyncResult(BaseModel):
    """Prompt 同步结果。"""

    categories: int
    templates: int
    versions: int
    skills: int


class PromptVersionCreate(BaseModel):
    """创建 Prompt 版本请求。"""

    version: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1)
    payload_json: dict[str, Any] = Field(default_factory=dict)


class PromptTemplateUpdate(BaseModel):
    """更新 Prompt 模板请求。"""

    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = None


class PromptVersionRead(BaseModel):
    """Prompt 版本响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    template_id: UUID
    version: str
    content: str
    payload_json: dict[str, Any]
    created_at: datetime


class PromptTemplateSummary(BaseModel):
    """Prompt 模板摘要。"""

    id: UUID
    slug: str
    name: str
    description: str | None
    category: str
    category_slug: str
    is_builtin: bool
    current_version: str | None
    created_at: datetime
    updated_at: datetime


class PromptTemplateDetail(PromptTemplateSummary):
    """Prompt 模板详情。"""

    current_version_content: str | None
    current_version_payload: dict[str, Any] | None
    versions: list[PromptVersionRead]


class PromptTestRunCreate(BaseModel):
    """创建 Prompt 测试运行请求。"""

    project_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    version_id: UUID | None = None
    input_json: dict[str, Any] = Field(default_factory=dict)


class PromptTestResultRead(BaseModel):
    """Prompt 测试结果响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    output_text: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    payload_json: dict[str, Any]
    created_at: datetime


class PromptTestRunRead(BaseModel):
    """Prompt 测试运行响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    template_id: UUID
    version_id: UUID | None
    user_id: UUID
    project_id: UUID | None
    provider_id: UUID | None
    model_id: UUID | None
    status: str
    duration_ms: int | None
    input_json: dict[str, Any]
    error_message: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    result: PromptTestResultRead | None = None


class AiProviderCreate(BaseModel):
    """创建 AI Provider 请求。"""

    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=120)
    provider_type: str = Field(default="fake", min_length=1, max_length=64)
    base_url: str | None = Field(default=None, max_length=500)
    payload_json: dict[str, Any] = Field(default_factory=dict)


class AiProviderUpdate(BaseModel):
    """更新 AI Provider 请求。"""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    base_url: str | None = Field(default=None, max_length=500)
    status: str | None = Field(default=None, max_length=32)
    is_enabled: bool | None = None
    payload_json: dict[str, Any] | None = None


class AiProviderRead(BaseModel):
    """AI Provider 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    provider_type: str
    base_url: str | None
    status: str
    is_enabled: bool
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class AiModelCreate(BaseModel):
    """创建 AI 模型请求。"""

    provider_id: UUID
    model_name: str = Field(min_length=1, max_length=180)
    display_name: str = Field(min_length=1, max_length=180)
    context_window: int | None = Field(default=None, ge=1)
    max_output_tokens: int | None = Field(default=None, ge=1)
    supports_streaming: bool = True
    is_default: bool = False
    is_enabled: bool = True
    payload_json: dict[str, Any] = Field(default_factory=dict)


class AiModelRead(BaseModel):
    """AI 模型响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider_id: UUID
    model_name: str
    display_name: str
    context_window: int | None
    max_output_tokens: int | None
    supports_streaming: bool
    is_default: bool
    is_enabled: bool
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class AiApiKeyCreate(BaseModel):
    """创建 AI API key 请求。"""

    name: str = Field(min_length=1, max_length=120)
    api_key: str = Field(min_length=1)
    project_id: UUID | None = None


class AiApiKeyRead(BaseModel):
    """AI API key 元数据响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    provider_id: UUID
    project_id: UUID | None
    name: str
    key_fingerprint: str
    masked_key: str
    status: str
    last_used_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AiKeyHealthRead(BaseModel):
    """AI key 健康检查响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider_id: UUID
    model_id: UUID | None
    api_key_id: UUID | None
    status: str
    latency_ms: int | None
    error_summary: str | None
    payload_json: dict[str, Any]
    created_at: datetime


class UsageRecordRead(BaseModel):
    """AI 用量记录响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    project_id: UUID | None
    provider_id: UUID | None
    model_id: UUID | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    duration_ms: int
    status: str
    purpose: str
    payload_json: dict[str, Any]
    created_at: datetime


class UsageSummary(BaseModel):
    """AI 用量汇总响应。"""

    total_prompt_tokens: int
    total_completion_tokens: int
    total_tokens: int
    total_duration_ms: int
    records: list[UsageRecordRead]


class GenerateTaskCreate(BaseModel):
    """创建生成任务请求。"""

    title: str | None = Field(default=None, min_length=1, max_length=180)
    prompt_template_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    input_json: dict[str, Any] = Field(default_factory=dict)


class GenerateArtifactRead(BaseModel):
    """生成结果 metadata 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    title: str
    status: str
    storage_key: str | None
    content_hash: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class VolumeDesignRead(GenerateArtifactRead):
    """分卷设计响应。"""

    outline_id: UUID | None
    volume_index: int


class ChapterPlanRead(GenerateArtifactRead):
    """章节规划响应。"""

    volume_id: UUID | None
    chapter_index: int


class BlueprintRead(GenerateArtifactRead):
    """蓝图响应。"""

    blueprint_type: str


class ChapterGenerateCreate(BaseModel):
    """创建章节正文生成任务请求。"""

    title: str | None = Field(default=None, min_length=1, max_length=180)
    chapter_plan_id: UUID | None = None
    prompt_template_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    context_id: str | None = Field(default=None, max_length=128)
    auto_rewrite: bool = False
    input_json: dict[str, Any] = Field(default_factory=dict)


class ChapterRewriteCreate(BaseModel):
    """创建章节改写任务请求。"""

    source_version_id: UUID | None = None
    rewrite_type: str = Field(default="polish", min_length=1, max_length=64)
    prompt_template_id: UUID | None = None
    provider_id: UUID | None = None
    model_id: UUID | None = None
    input_json: dict[str, Any] = Field(default_factory=dict)


class ChapterRead(GenerateArtifactRead):
    """章节 metadata 响应。"""

    chapter_plan_id: UUID | None
    chapter_index: int


class ChapterVersionRead(BaseModel):
    """章节版本 metadata 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chapter_id: UUID
    version_number: int
    storage_key: str | None
    content_hash: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ChapterDetailRead(ChapterRead):
    """章节详情响应。"""

    versions: list[ChapterVersionRead] = Field(default_factory=list)


class ContextPackageCreate(BaseModel):
    """创建上下文包请求。"""

    scope_type: str = Field(default="project", min_length=1, max_length=64)
    target_id: UUID | None = None
    generation_type: str = Field(default="general", min_length=1, max_length=64)
    token_budget: int | None = Field(default=None, ge=1)
    payload_json: dict[str, Any] = Field(default_factory=dict)


class ContextPackageRead(BaseModel):
    """上下文包 metadata 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    context_id: str
    project_id: UUID
    scope_type: str
    target_id: UUID | None
    generation_type: str
    source_hash: str
    storage_key: str | None
    content_hash: str | None
    token_estimate: int
    status: str
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class FactSnapshotCreate(BaseModel):
    """创建事实快照请求。"""

    payload_json: dict[str, Any] = Field(default_factory=dict)


class FactSnapshotRead(BaseModel):
    """事实快照响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    snapshot_version: int
    source_hash: str
    fact_count: int
    storage_key: str | None
    content_hash: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ValidationResultRead(BaseModel):
    """校验结果响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    target_type: str
    target_id: UUID | None
    check_type: str
    status: str
    severity: str
    message: str
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class IndexItemRead(BaseModel):
    """索引项响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    source_type: str
    source_id: UUID | None
    title: str
    storage_key: str | None
    content_hash: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ChapterChunkRead(BaseModel):
    """章节 chunk 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chapter_id: UUID
    chunk_index: int
    storage_key: str | None
    content_hash: str | None
    token_estimate: int
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class AgentRunCreate(BaseModel):
    """创建 Agent run 请求。"""

    project_id: UUID
    title: str = Field(default="Agent Run", min_length=1, max_length=180)
    mode: str = Field(default="writer", min_length=1, max_length=64)
    input_json: dict[str, Any] = Field(default_factory=dict)


class AgentMessageCreate(BaseModel):
    """创建 Agent 消息请求。"""

    role: str = Field(default="user", min_length=1, max_length=32)
    content: str = Field(min_length=1)
    payload_json: dict[str, Any] = Field(default_factory=dict)


class AgentMessageRead(BaseModel):
    """Agent 消息响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    role: str
    content: str
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ToolResultRead(BaseModel):
    """Tool result 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tool_call_id: UUID
    status: str
    result_json: dict[str, Any]
    error_message: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class ToolCallRead(BaseModel):
    """Tool call 响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    user_id: UUID
    project_id: UUID
    tool_name: str
    tool_type: str
    status: str
    arguments_json: dict[str, Any]
    preview_json: dict[str, Any]
    decision_json: dict[str, Any] | None
    error_message: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    results: list[ToolResultRead] = Field(default_factory=list)


class AgentEventCreate(BaseModel):
    """创建 Agent 事件请求。"""

    event_type: str = Field(min_length=1, max_length=32)
    phase: str = Field(min_length=1, max_length=32)
    percent: int | None = Field(default=None, ge=0, le=100)
    message: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class AgentEventRead(BaseModel):
    """Agent 事件响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    event_type: str
    type: str
    phase: str
    percent: int | None
    message: str | None
    payload_json: dict[str, Any]
    created_at: datetime


class AgentRunSummary(BaseModel):
    """Agent run 摘要。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    project_id: UUID
    title: str
    mode: str
    status: str
    phase: str
    percent: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class AgentRunRead(AgentRunSummary):
    """Agent run 详情。"""

    input_json: dict[str, Any]
    result_json: dict[str, Any] | None
    payload_json: dict[str, Any]
    messages: list[AgentMessageRead] = Field(default_factory=list)
    events: list[AgentEventRead] = Field(default_factory=list)
    tool_calls: list[ToolCallRead] = Field(default_factory=list)


class ToolDecisionRequest(BaseModel):
    """Tool call confirm/reject 请求。"""

    comment: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class TaskCreate(BaseModel):
    """创建后台任务请求。"""

    project_id: UUID
    job_type: str = Field(default="demo_generation", min_length=1, max_length=64)
    title: str = Field(default="Demo 生成任务", min_length=1, max_length=180)
    input_json: dict[str, Any] = Field(default_factory=dict)


class TaskRead(BaseModel):
    """后台任务响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    batch_id: UUID | None
    celery_task_id: str | None
    job_type: str
    title: str
    status: str
    phase: str
    percent: int
    input_json: dict[str, Any]
    result_json: dict[str, Any] | None
    error_message: str | None
    payload_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class TaskEventCreate(BaseModel):
    """创建任务事件请求。"""

    event_type: str = Field(min_length=1, max_length=32)
    phase: str = Field(min_length=1, max_length=32)
    percent: int | None = Field(default=None, ge=0, le=100)
    message: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class TaskEventRead(BaseModel):
    """任务事件响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    event_type: str
    type: str
    phase: str
    percent: int | None
    message: str | None
    payload_json: dict[str, Any]
    created_at: datetime


class TaskActionResult(BaseModel):
    """任务操作响应。"""

    job_id: UUID
    status: str
    message: str


class LegacyImportRequest(BaseModel):
    """旧 Storage dry-run 请求。"""

    source_path: str


class LegacyImportReport(BaseModel):
    """旧 Storage dry-run 报告。"""

    source_path: str
    project_count: int
    file_count: int
    recognized_entity_count: int
    skipped_count: int
    errors: list[str]
    actions: list[str]
