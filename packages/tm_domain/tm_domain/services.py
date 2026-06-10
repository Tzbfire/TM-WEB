"""领域服务。"""

import hashlib
import json
import re
from collections.abc import Sequence
from typing import Any, TypeVar, cast
from uuid import UUID

from sqlalchemy import Select, or_, select
from sqlalchemy.orm import Session
from tm_ai.providers import build_adapter
from tm_ai.runtime import ChatMessage, ChatRequest
from tm_ai.security import build_secret_ref, fingerprint_key, mask_key

from tm_domain import models
from tm_domain.schemas import (
    AgentEventCreate,
    AgentMessageCreate,
    AgentRunCreate,
    AiApiKeyCreate,
    AiModelCreate,
    AiProviderCreate,
    AiProviderUpdate,
    ChapterGenerateCreate,
    ChapterRewriteCreate,
    ContextPackageCreate,
    DesignEntityCreate,
    DesignEntityUpdate,
    FactSnapshotCreate,
    GenerateTaskCreate,
    ProjectCreate,
    PromptTemplateUpdate,
    PromptTestRunCreate,
    PromptVersionCreate,
    TaskCreate,
    TaskEventCreate,
    ToolDecisionRequest,
    UserCreate,
)

ProjectEntity = TypeVar("ProjectEntity", bound=models.ProjectEntityMixin)

DESIGN_ENTITY_MODELS: dict[str, type[Any]] = {
    "world-rules": models.WorldRule,
    "characters": models.Character,
    "factions": models.Faction,
    "locations": models.Location,
    "plot-rules": models.PlotRule,
    "creative-materials": models.CreativeMaterial,
    "module-categories": models.ModuleCategory,
}

GENERATE_ARTIFACT_MODELS: dict[str, type[models.GeneratedContentMixin]] = {
    "outlines": models.Outline,
    "volumes": models.VolumeDesign,
    "chapter-plans": models.ChapterPlan,
    "blueprints": models.Blueprint,
}

GENERATE_JOB_TYPES: dict[str, str] = {
    "outlines": "generate_outline",
    "volumes": "generate_volume",
    "chapter-plans": "generate_chapter_plan",
    "blueprints": "generate_blueprint",
    "chapters": "generate_chapter",
}

CONTEXT_SOURCE_ENTITY_TYPES = (
    "world-rules",
    "characters",
    "factions",
    "locations",
    "plot-rules",
    "creative-materials",
)

REBUILD_INDEX_JOB_TYPE = "rebuild_index"
CHAPTER_BODY_JOB_TYPE = "generate_chapter_body"
CHAPTER_REWRITE_JOB_TYPE = "rewrite_chapter"
CHAPTER_JOB_TYPES = {CHAPTER_BODY_JOB_TYPE, CHAPTER_REWRITE_JOB_TYPE}
REWRITE_TYPES = {"polish", "dialogue", "scene", "emotion", "pace", "concise", "fix_validation"}

TASK_STATUSES = {"queued", "running", "retrying", "succeeded", "failed", "cancelled"}
TASK_TERMINAL_STATUSES = {"succeeded", "failed", "cancelled"}
TASK_PHASES = {
    "preparing",
    "thinking",
    "drafting",
    "rewriting",
    "validating",
    "polishing",
    "persisting",
    "done",
    "failed",
    "cancelled",
}
TASK_EVENT_TYPES = {
    "progress",
    "chunk",
    "thinking",
    "tool_call",
    "tool_result",
    "warning",
    "error",
    "done",
}

AGENT_STATUSES = {"queued", "running", "waiting_confirm", "succeeded", "failed", "cancelled"}
AGENT_TERMINAL_STATUSES = {"succeeded", "failed", "cancelled"}
AGENT_PHASES = {
    "preparing",
    "reading",
    "thinking",
    "planning",
    "waiting_confirm",
    "applying",
    "done",
    "failed",
    "cancelled",
}
AGENT_EVENT_TYPES = {
    "message",
    "thinking",
    "tool_call",
    "tool_result",
    "warning",
    "error",
    "done",
}
TOOL_CALL_STATUSES = {
    "previewed",
    "waiting_confirm",
    "confirmed",
    "rejected",
    "applied",
    "failed",
}
READ_TOOL_NAMES = {"project.summary", "design.list", "chapter.list", "validation.list"}
WRITE_TOOL_NAMES = {"design.create", "design.update"}


class DomainError(ValueError):
    """领域服务错误。"""


class NotFoundError(DomainError):
    """资源不存在。"""


class PermissionDeniedError(DomainError):
    """没有访问资源的权限。"""


class ConflictError(DomainError):
    """资源状态冲突。"""


def create_user(session: Session, data: UserCreate) -> models.User:
    """创建用户。"""

    existing = session.scalar(select(models.User).where(models.User.email == data.email))
    if existing is not None:
        raise ConflictError("用户邮箱已存在")
    user = models.User(email=data.email, display_name=data.display_name)
    session.add(user)
    session.flush()
    return user


def get_user(session: Session, user_id: UUID) -> models.User:
    """读取用户。"""

    user = session.get(models.User, user_id)
    if user is None:
        raise NotFoundError("用户不存在")
    return user


def create_project(session: Session, owner_id: UUID, data: ProjectCreate) -> models.Project:
    """创建项目并建立 owner 成员关系。"""

    owner = get_user(session, owner_id)
    project = models.Project(
        owner_id=owner.id,
        name=data.name,
        description=data.description,
        payload_json=data.payload_json,
    )
    session.add(project)
    session.flush()
    membership = models.ProjectMember(project_id=project.id, user_id=owner.id, role="owner")
    session.add(membership)
    session.flush()
    return project


def project_access_query(user_id: UUID) -> Select[tuple[models.Project]]:
    """构造用户可访问项目查询。"""

    return (
        select(models.Project)
        .join(models.ProjectMember, models.ProjectMember.project_id == models.Project.id)
        .where(models.ProjectMember.user_id == user_id)
        .order_by(models.Project.created_at.desc())
    )


def list_projects_for_user(session: Session, user_id: UUID) -> Sequence[models.Project]:
    """列出用户可访问项目。"""

    get_user(session, user_id)
    return session.scalars(project_access_query(user_id)).all()


def get_project_for_user(session: Session, user_id: UUID, project_id: UUID) -> models.Project:
    """按用户作用域读取项目。"""

    project = session.scalar(project_access_query(user_id).where(models.Project.id == project_id))
    if project is None:
        raise NotFoundError("项目不存在或无权访问")
    return project


def ensure_project_member(
    session: Session, user_id: UUID, project_id: UUID
) -> models.ProjectMember:
    """确认用户是项目成员。"""

    membership = session.scalar(
        select(models.ProjectMember).where(
            models.ProjectMember.user_id == user_id,
            models.ProjectMember.project_id == project_id,
        )
    )
    if membership is None:
        raise PermissionDeniedError("用户不是项目成员")
    return membership


def get_design_entity_model(entity_type: str) -> type[Any]:
    """根据 URL 类型获取设计实体模型。"""

    model = DESIGN_ENTITY_MODELS.get(entity_type)
    if model is None:
        raise NotFoundError("设计实体类型不存在")
    return model


def list_design_entities(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    entity_type: str,
    search: str | None = None,
    category: str | None = None,
    tag: str | None = None,
) -> Sequence[models.ProjectEntityMixin]:
    """列出项目内设计实体。"""

    ensure_project_member(session, user_id, project_id)
    model = get_design_entity_model(entity_type)
    statement = select(model).where(model.project_id == project_id)
    if search:
        keyword = f"%{search}%"
        statement = statement.where(
            or_(model.name.ilike(keyword), model.description.ilike(keyword))
        )
    entities = session.scalars(statement.order_by(model.created_at.desc())).all()
    if category is not None:
        entities = [
            entity for entity in entities if entity.payload_json.get("category") == category
        ]
    if tag is not None:
        entities = [
            entity
            for entity in entities
            if tag in cast(list[str], entity.payload_json.get("tags", []))
        ]
    return entities


def create_design_entity(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    entity_type: str,
    data: DesignEntityCreate,
) -> models.ProjectEntityMixin:
    """创建设计实体。"""

    ensure_project_member(session, user_id, project_id)
    model = get_design_entity_model(entity_type)
    entity = model(
        project_id=project_id,
        name=data.name,
        description=data.description,
        payload_json=data.payload_json,
    )
    session.add(entity)
    session.flush()
    return cast(models.ProjectEntityMixin, entity)


def get_design_entity(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
) -> models.ProjectEntityMixin:
    """读取设计实体。"""

    ensure_project_member(session, user_id, project_id)
    model = get_design_entity_model(entity_type)
    entity = session.scalar(
        select(model).where(model.project_id == project_id, model.id == entity_id)
    )
    if entity is None:
        raise NotFoundError("设计实体不存在")
    return cast(models.ProjectEntityMixin, entity)


def update_design_entity(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
    data: DesignEntityUpdate,
) -> models.ProjectEntityMixin:
    """更新设计实体。"""

    entity = get_design_entity(session, user_id, project_id, entity_type, entity_id)
    if data.name is not None:
        entity.name = data.name
    if data.description is not None:
        entity.description = data.description
    if data.payload_json is not None:
        entity.payload_json = data.payload_json
    session.flush()
    return entity



def delete_design_entity(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
) -> None:
    """删除设计实体。"""

    entity = get_design_entity(session, user_id, project_id, entity_type, entity_id)
    session.delete(entity)
    session.flush()


def _latest_prompt_version(
    session: Session, template_id: UUID
) -> models.PromptVersion | None:
    """读取模板最新版本。"""

    return session.scalars(
        select(models.PromptVersion)
        .where(models.PromptVersion.template_id == template_id)
        .order_by(models.PromptVersion.created_at.desc())
    ).first()


def list_prompt_templates(
    session: Session,
    category_slug: str | None = None,
    builtin: bool | None = None,
) -> Sequence[tuple[models.PromptTemplate, models.PromptCategory, models.PromptVersion | None]]:
    """列出 Prompt 模板。"""

    statement = select(models.PromptTemplate, models.PromptCategory).join(
        models.PromptCategory, models.PromptCategory.id == models.PromptTemplate.category_id
    )
    if category_slug is not None:
        statement = statement.where(models.PromptCategory.slug == category_slug)
    if builtin is not None:
        statement = statement.where(models.PromptTemplate.is_builtin == builtin)
    rows = session.execute(statement.order_by(models.PromptTemplate.created_at.desc())).all()
    return [
        (template, category, _latest_prompt_version(session, template.id))
        for template, category in rows
    ]


def get_prompt_template_detail(
    session: Session, template_id: UUID
) -> tuple[models.PromptTemplate, models.PromptCategory, list[models.PromptVersion]]:
    """读取 Prompt 模板详情。"""

    row = session.execute(
        select(models.PromptTemplate, models.PromptCategory)
        .join(models.PromptCategory, models.PromptCategory.id == models.PromptTemplate.category_id)
        .where(models.PromptTemplate.id == template_id)
    ).first()
    if row is None:
        raise NotFoundError("Prompt 模板不存在")
    versions = list(
        session.scalars(
            select(models.PromptVersion)
            .where(models.PromptVersion.template_id == template_id)
            .order_by(models.PromptVersion.created_at.desc())
        ).all()
    )
    return row[0], row[1], versions


def update_prompt_template(
    session: Session, template_id: UUID, data: PromptTemplateUpdate
) -> models.PromptTemplate:
    """更新 Prompt 模板元数据。"""

    template = session.get(models.PromptTemplate, template_id)
    if template is None:
        raise NotFoundError("Prompt 模板不存在")
    if data.name is not None:
        template.name = data.name
    if data.description is not None:
        template.description = data.description
    session.flush()
    return template


def create_prompt_version(
    session: Session, template_id: UUID, data: PromptVersionCreate
) -> models.PromptVersion:
    """创建 Prompt 新版本。"""

    template = session.get(models.PromptTemplate, template_id)
    if template is None:
        raise NotFoundError("Prompt 模板不存在")
    existing = session.scalar(
        select(models.PromptVersion).where(
            models.PromptVersion.template_id == template_id,
            models.PromptVersion.version == data.version,
        )
    )
    if existing is not None:
        raise ConflictError("Prompt 版本已存在")
    version = models.PromptVersion(template_id=template_id, **data.model_dump())
    session.add(version)
    session.flush()
    return version


def _default_provider(session: Session) -> models.AiProvider:
    """读取或创建默认 fake Provider。"""

    provider = session.scalar(select(models.AiProvider).where(models.AiProvider.slug == "fake"))
    if provider is None:
        provider = models.AiProvider(
            name="Fake Provider",
            slug="fake",
            provider_type="fake",
            status="active",
            is_enabled=True,
            payload_json={},
        )
        session.add(provider)
        session.flush()
    return provider


def _default_model(session: Session, provider: models.AiProvider) -> models.AiModel:
    """读取或创建默认 fake 模型。"""

    model = session.scalar(
        select(models.AiModel).where(
            models.AiModel.provider_id == provider.id,
            models.AiModel.model_name == "fake-model",
        )
    )
    if model is None:
        model = models.AiModel(
            provider_id=provider.id,
            model_name="fake-model",
            display_name="Fake Model",
            context_window=128000,
            max_output_tokens=4096,
            supports_streaming=True,
            is_default=True,
            is_enabled=True,
            payload_json={},
        )
        session.add(model)
        session.flush()
    return model


def run_prompt_test(
    session: Session,
    user_id: UUID,
    template_id: UUID,
    data: PromptTestRunCreate,
) -> tuple[models.PromptTestRun, models.PromptTestResult]:
    """运行一次 Prompt 测试并记录 usage。"""

    get_user(session, user_id)
    if data.project_id is not None:
        ensure_project_member(session, user_id, data.project_id)
    template, _category, versions = get_prompt_template_detail(session, template_id)
    version = session.get(models.PromptVersion, data.version_id) if data.version_id else None
    if version is None:
        version = versions[0] if versions else None
    if version is None:
        raise ConflictError("Prompt 模板没有可测试版本")
    provider = (
        session.get(models.AiProvider, data.provider_id)
        if data.provider_id
        else _default_provider(session)
    )
    if provider is None:
        raise NotFoundError("AI Provider 不存在")
    model = (
        session.get(models.AiModel, data.model_id)
        if data.model_id
        else _default_model(session, provider)
    )
    if model is None:
        raise NotFoundError("AI 模型不存在")

    adapter = build_adapter(provider.provider_type, base_url=provider.base_url)
    request = ChatRequest(
        messages=[
            ChatMessage(role="system", content=version.content),
            ChatMessage(role="user", content=str(data.input_json)),
        ],
        model=model.model_name,
        metadata={"template_slug": template.slug},
    )
    result = adapter.chat(request)
    run = models.PromptTestRun(
        template_id=template_id,
        version_id=version.id,
        user_id=user_id,
        project_id=data.project_id,
        provider_id=provider.id,
        model_id=model.id,
        status="succeeded",
        duration_ms=result.duration_ms,
        input_json=data.input_json,
        payload_json={"model": result.model},
    )
    session.add(run)
    session.flush()
    test_result = models.PromptTestResult(
        run_id=run.id,
        output_text=result.content,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        payload_json=result.metadata,
    )
    session.add(test_result)
    usage = models.UsageRecord(
        user_id=user_id,
        project_id=data.project_id,
        provider_id=provider.id,
        model_id=model.id,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        total_tokens=result.total_tokens,
        duration_ms=result.duration_ms,
        status="succeeded",
        purpose="prompt_test",
        payload_json={"run_id": str(run.id)},
    )
    session.add(usage)
    session.flush()
    return run, test_result


def list_prompt_test_runs(
    session: Session, user_id: UUID
) -> Sequence[tuple[models.PromptTestRun, models.PromptTestResult | None]]:
    """列出当前用户 Prompt 测试运行。"""

    get_user(session, user_id)
    runs = session.scalars(
        select(models.PromptTestRun)
        .where(models.PromptTestRun.user_id == user_id)
        .order_by(models.PromptTestRun.created_at.desc())
    ).all()
    rows: list[tuple[models.PromptTestRun, models.PromptTestResult | None]] = []
    for run in runs:
        result = session.scalar(
            select(models.PromptTestResult).where(models.PromptTestResult.run_id == run.id)
        )
        rows.append((run, result))
    return rows


def create_ai_provider(session: Session, data: AiProviderCreate) -> models.AiProvider:
    """创建 AI Provider。"""

    existing = session.scalar(select(models.AiProvider).where(models.AiProvider.slug == data.slug))
    if existing is not None:
        raise ConflictError("AI Provider slug 已存在")
    provider = models.AiProvider(**data.model_dump(), status="active", is_enabled=True)
    session.add(provider)
    session.flush()
    return provider


def list_ai_providers(session: Session) -> Sequence[models.AiProvider]:
    """列出 AI Provider。"""

    return session.scalars(
        select(models.AiProvider).order_by(models.AiProvider.created_at.desc())
    ).all()


def update_ai_provider(
    session: Session, provider_id: UUID, data: AiProviderUpdate
) -> models.AiProvider:
    """更新 AI Provider。"""

    provider = session.get(models.AiProvider, provider_id)
    if provider is None:
        raise NotFoundError("AI Provider 不存在")
    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(provider, key, value)
    session.flush()
    return provider


def create_ai_model(session: Session, data: AiModelCreate) -> models.AiModel:
    """创建 AI 模型。"""

    provider = session.get(models.AiProvider, data.provider_id)
    if provider is None:
        raise NotFoundError("AI Provider 不存在")
    existing = session.scalar(
        select(models.AiModel).where(
            models.AiModel.provider_id == data.provider_id,
            models.AiModel.model_name == data.model_name,
        )
    )
    if existing is not None:
        raise ConflictError("AI 模型已存在")
    model = models.AiModel(**data.model_dump())
    session.add(model)
    session.flush()
    return model


def list_ai_models(session: Session) -> Sequence[models.AiModel]:
    """列出 AI 模型。"""

    return session.scalars(select(models.AiModel).order_by(models.AiModel.created_at.desc())).all()


def create_ai_api_key(
    session: Session,
    user_id: UUID,
    provider_id: UUID,
    data: AiApiKeyCreate,
) -> models.AiApiKey:
    """创建 AI API key 元数据。"""

    get_user(session, user_id)
    provider = session.get(models.AiProvider, provider_id)
    if provider is None:
        raise NotFoundError("AI Provider 不存在")
    if data.project_id is not None:
        ensure_project_member(session, user_id, data.project_id)
    fingerprint = fingerprint_key(data.api_key)
    key = models.AiApiKey(
        user_id=user_id,
        provider_id=provider_id,
        project_id=data.project_id,
        name=data.name,
        key_fingerprint=fingerprint,
        masked_key=mask_key(data.api_key),
        secret_ref=build_secret_ref(fingerprint),
        status="active",
    )
    session.add(key)
    session.flush()
    return key


def run_provider_health_check(
    session: Session,
    provider_id: UUID,
    model_id: UUID | None = None,
) -> models.AiKeyHealth:
    """执行 Provider health check。"""

    provider = session.get(models.AiProvider, provider_id)
    if provider is None:
        raise NotFoundError("AI Provider 不存在")
    model = session.get(models.AiModel, model_id) if model_id else _default_model(session, provider)
    if model is None:
        raise NotFoundError("AI 模型不存在")
    adapter = build_adapter(provider.provider_type, base_url=provider.base_url)
    result = adapter.chat(
        ChatRequest(
            messages=[ChatMessage(role="user", content="health check")],
            model=model.model_name,
        )
    )
    health = models.AiKeyHealth(
        provider_id=provider.id,
        model_id=model.id,
        api_key_id=None,
        status="healthy",
        latency_ms=result.duration_ms,
        error_summary=None,
        payload_json={"total_tokens": result.total_tokens},
    )
    session.add(health)
    session.flush()
    return health


def list_usage_records(session: Session, user_id: UUID) -> Sequence[models.UsageRecord]:
    """列出当前用户 usage records。"""

    get_user(session, user_id)
    return session.scalars(
        select(models.UsageRecord)
        .where(models.UsageRecord.user_id == user_id)
        .order_by(models.UsageRecord.created_at.desc())
    ).all()


def get_generate_artifact_model(artifact_type: str) -> type[models.GeneratedContentMixin]:
    """根据 URL 类型获取生成结果模型。"""

    model = GENERATE_ARTIFACT_MODELS.get(artifact_type)
    if model is None:
        raise NotFoundError("生成结果类型不存在")
    return model


def _input_uuid(input_json: dict[str, Any], key: str) -> UUID | None:
    """从任务输入中读取 UUID。"""

    value = input_json.get(key)
    if value is None:
        return None
    return value if isinstance(value, UUID) else UUID(str(value))


def _context_source_payload(session: Session, project_id: UUID) -> dict[str, Any]:
    """汇总上下文来源 metadata。"""

    design_entities: dict[str, list[dict[str, Any]]] = {}
    for entity_type, model in DESIGN_ENTITY_MODELS.items():
        if entity_type == "module-categories":
            continue
        entities = session.scalars(
            select(model).where(model.project_id == project_id).order_by(model.created_at.asc())
        ).all()
        design_entities[entity_type] = [
            {
                "id": str(entity.id),
                "name": entity.name,
                "description": entity.description,
                "payload_json": entity.payload_json,
                "updated_at": entity.updated_at.isoformat() if entity.updated_at else None,
            }
            for entity in entities
        ]
    chapter_plans = session.scalars(
        select(models.ChapterPlan)
        .where(models.ChapterPlan.project_id == project_id)
        .order_by(
            models.ChapterPlan.chapter_index.asc(),
            models.ChapterPlan.created_at.asc(),
        )
    ).all()
    chapters = session.scalars(
        select(models.GeneratedChapter)
        .where(models.GeneratedChapter.project_id == project_id)
        .order_by(
            models.GeneratedChapter.chapter_index.asc(),
            models.GeneratedChapter.created_at.asc(),
        )
    ).all()
    return {
        "design_entities": design_entities,
        "chapter_plans": [
            {
                "id": str(plan.id),
                "title": plan.title,
                "chapter_index": plan.chapter_index,
                "storage_key": plan.storage_key,
                "content_hash": plan.content_hash,
                "payload_json": plan.payload_json,
            }
            for plan in chapter_plans
        ],
        "chapters": [
            {
                "id": str(chapter.id),
                "title": chapter.title,
                "chapter_index": chapter.chapter_index,
                "storage_key": chapter.storage_key,
                "content_hash": chapter.content_hash,
                "payload_json": chapter.payload_json,
            }
            for chapter in chapters
        ],
    }


def _stable_hash(payload: dict[str, Any]) -> str:
    """计算稳定哈希。"""

    source = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def _token_estimate(payload: dict[str, Any]) -> int:
    """估算上下文 token。"""

    source = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return max(1, len(source) // 4)


def _record_validation_result(
    session: Session,
    project_id: UUID,
    target_type: str,
    target_id: UUID | None,
    check_type: str,
    result_status: str,
    severity: str,
    message: str,
    payload_json: dict[str, Any] | None = None,
) -> models.ValidationResult:
    """写入一条校验结果。"""

    result = models.ValidationResult(
        project_id=project_id,
        target_type=target_type,
        target_id=target_id,
        check_type=check_type,
        status=result_status,
        severity=severity,
        message=message,
        payload_json=payload_json or {},
    )
    session.add(result)
    session.flush()
    return result


def build_context_package(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    data: ContextPackageCreate,
) -> models.ContextPackage:
    """构建或复用上下文包 metadata。"""

    ensure_project_member(session, user_id, project_id)
    context_sources = _context_source_payload(session, project_id)
    source_payload = {
        "scope_type": data.scope_type,
        "target_id": str(data.target_id) if data.target_id else None,
        "generation_type": data.generation_type,
        "sources": context_sources,
        "request": data.payload_json,
    }
    source_hash = _stable_hash(source_payload)
    existing = session.scalar(
        select(models.ContextPackage).where(
            models.ContextPackage.project_id == project_id,
            models.ContextPackage.source_hash == source_hash,
            models.ContextPackage.status == "succeeded",
        )
    )
    if existing is not None:
        return existing
    context_id = f"ctx_{source_hash[:24]}"
    content_hash = _stable_hash({"context_id": context_id, "source_hash": source_hash})
    package = models.ContextPackage(
        context_id=context_id,
        project_id=project_id,
        scope_type=data.scope_type,
        target_id=data.target_id,
        generation_type=data.generation_type,
        source_hash=source_hash,
        storage_key=f"projects/{project_id}/context/{context_id}.json",
        content_hash=content_hash,
        token_estimate=_token_estimate(source_payload),
        status="succeeded",
        payload_json={
            "summary": "上下文包已构建",
            "source_counts": {
                "design_entities": sum(
                    len(items) for items in context_sources["design_entities"].values()
                ),
                "chapter_plans": len(context_sources["chapter_plans"]),
                "chapters": len(context_sources["chapters"]),
            },
            "token_budget": data.token_budget,
            "request": data.payload_json,
        },
    )
    session.add(package)
    session.flush()
    history = models.PackageHistory(
        context_package_id=package.id,
        status="succeeded",
        payload_json={"source_hash": source_hash, "context_id": context_id},
    )
    session.add(history)
    session.flush()
    return package


def list_context_packages(
    session: Session, user_id: UUID, project_id: UUID
) -> Sequence[models.ContextPackage]:
    """列出上下文包。"""

    ensure_project_member(session, user_id, project_id)
    return session.scalars(
        select(models.ContextPackage)
        .where(models.ContextPackage.project_id == project_id)
        .order_by(models.ContextPackage.created_at.desc())
    ).all()


def get_context_package(
    session: Session, user_id: UUID, project_id: UUID, context_id: str
) -> models.ContextPackage:
    """读取上下文包。"""

    ensure_project_member(session, user_id, project_id)
    package = session.scalar(
        select(models.ContextPackage).where(
            models.ContextPackage.project_id == project_id,
            models.ContextPackage.context_id == context_id,
        )
    )
    if package is None:
        raise NotFoundError("上下文包不存在")
    return package


def create_fact_snapshot(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    data: FactSnapshotCreate,
) -> models.FactSnapshot:
    """创建事实快照。"""

    ensure_project_member(session, user_id, project_id)
    source_payload = _context_source_payload(session, project_id)
    facts: list[dict[str, Any]] = []
    for entity_type, entities in source_payload["design_entities"].items():
        facts.extend(
            {
                "source_type": entity_type,
                "source_id": entity["id"],
                "title": entity["name"],
            }
            for entity in entities
        )
    facts.extend(
        {"source_type": "chapter-plans", "source_id": plan["id"], "title": plan["title"]}
        for plan in source_payload["chapter_plans"]
    )
    facts.extend(
        {"source_type": "chapters", "source_id": chapter["id"], "title": chapter["title"]}
        for chapter in source_payload["chapters"]
    )
    source_hash = _stable_hash({"facts": facts, "request": data.payload_json})
    latest = session.scalars(
        select(models.FactSnapshot)
        .where(models.FactSnapshot.project_id == project_id)
        .order_by(models.FactSnapshot.snapshot_version.desc())
    ).first()
    snapshot_version = 1 if latest is None else latest.snapshot_version + 1
    content_hash = _stable_hash({"snapshot_version": snapshot_version, "source_hash": source_hash})
    snapshot = models.FactSnapshot(
        project_id=project_id,
        snapshot_version=snapshot_version,
        source_hash=source_hash,
        fact_count=len(facts),
        storage_key=f"projects/{project_id}/facts/snapshots/{snapshot_version}.json",
        content_hash=content_hash,
        payload_json={"facts": facts, "request": data.payload_json},
    )
    session.add(snapshot)
    session.flush()
    return snapshot


def list_fact_snapshots(
    session: Session, user_id: UUID, project_id: UUID
) -> Sequence[models.FactSnapshot]:
    """列出事实快照。"""

    ensure_project_member(session, user_id, project_id)
    return session.scalars(
        select(models.FactSnapshot)
        .where(models.FactSnapshot.project_id == project_id)
        .order_by(models.FactSnapshot.snapshot_version.desc())
    ).all()


def run_generation_gate(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    artifact_type: str,
    data: GenerateTaskCreate,
) -> None:
    """执行生成前门控校验。"""

    ensure_project_member(session, user_id, project_id)
    source_payload = _context_source_payload(session, project_id)
    design_count = sum(len(items) for items in source_payload["design_entities"].values())
    checks: list[tuple[str, str, str, str, dict[str, Any]]] = []
    if design_count == 0:
        checks.append(("required_design", "failed", "error", "项目缺少必要设计资料", {}))
    else:
        checks.append(
            (
                "required_design",
                "passed",
                "info",
                "项目设计资料可用",
                {"count": design_count},
            )
        )
    if artifact_type == "chapters" and not data.input_json.get("chapter_plan_id"):
        checks.append(("chapter_plan", "failed", "error", "章节生成必须指定章节规划", {}))
    token_budget = int(data.input_json.get("token_budget", 128000))
    estimate = _token_estimate(source_payload)
    if estimate > token_budget:
        checks.append(
            (
                "token_budget",
                "failed",
                "error",
                "上下文 token 估算超过预算",
                {"token_estimate": estimate, "token_budget": token_budget},
            )
        )
    else:
        checks.append(
            (
                "token_budget",
                "passed",
                "info",
                "上下文 token 估算在预算内",
                {"token_estimate": estimate, "token_budget": token_budget},
            )
        )
    failed_messages = []
    for check_type, result_status, severity, message, payload_json in checks:
        _record_validation_result(
            session,
            project_id,
            target_type=artifact_type,
            target_id=None,
            check_type=check_type,
            result_status=result_status,
            severity=severity,
            message=message,
            payload_json=payload_json,
        )
        if result_status == "failed":
            failed_messages.append(message)
    if failed_messages:
        raise ConflictError("；".join(failed_messages))


def list_validation_results(
    session: Session, user_id: UUID, project_id: UUID
) -> Sequence[models.ValidationResult]:
    """列出校验结果。"""

    ensure_project_member(session, user_id, project_id)
    return session.scalars(
        select(models.ValidationResult)
        .where(models.ValidationResult.project_id == project_id)
        .order_by(models.ValidationResult.created_at.desc())
    ).all()


def create_index_rebuild_task(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    input_json: dict[str, Any] | None = None,
) -> models.GenerationJob:
    """创建索引重建后台任务。"""

    return create_task(
        session,
        user_id,
        TaskCreate(
            project_id=project_id,
            job_type=REBUILD_INDEX_JOB_TYPE,
            title="重建项目索引",
            input_json=input_json or {},
        ),
    )


def rebuild_project_index(session: Session, job: models.GenerationJob) -> dict[str, Any]:
    """重建项目索引 metadata。"""

    project_id = job.project_id
    existing_chunks = session.scalars(
        select(models.ChapterChunk)
        .join(models.GeneratedChapter, models.GeneratedChapter.id == models.ChapterChunk.chapter_id)
        .where(models.GeneratedChapter.project_id == project_id)
    ).all()
    for chunk in existing_chunks:
        session.delete(chunk)
    for item in session.scalars(
        select(models.IndexItem).where(models.IndexItem.project_id == project_id)
    ).all():
        session.delete(item)
    session.flush()

    index_count = 0
    chunk_count = 0
    chapters = session.scalars(
        select(models.GeneratedChapter)
        .where(models.GeneratedChapter.project_id == project_id)
        .order_by(models.GeneratedChapter.chapter_index.asc())
    ).all()
    for chapter in chapters:
        item = models.IndexItem(
            project_id=project_id,
            source_type="chapter",
            source_id=chapter.id,
            title=chapter.title,
            storage_key=chapter.storage_key,
            content_hash=chapter.content_hash,
            payload_json={
                "chapter_index": chapter.chapter_index,
                "summary": chapter.payload_json.get("summary"),
            },
        )
        session.add(item)
        index_count += 1
        versions = session.scalars(
            select(models.ChapterVersion)
            .where(models.ChapterVersion.chapter_id == chapter.id)
            .order_by(models.ChapterVersion.version_number.asc())
        ).all()
        for version in versions or []:
            chunk_payload = {
                "chapter_id": str(chapter.id),
                "version_number": version.version_number,
                "summary": version.payload_json.get("summary"),
            }
            chunk = models.ChapterChunk(
                chapter_id=chapter.id,
                chunk_index=version.version_number,
                storage_key=version.storage_key,
                content_hash=version.content_hash,
                token_estimate=_token_estimate(chunk_payload),
                payload_json=chunk_payload,
            )
            session.add(chunk)
            chunk_count += 1
    session.flush()
    return {"index_items": index_count, "chapter_chunks": chunk_count}


def list_index_items(
    session: Session, user_id: UUID, project_id: UUID
) -> Sequence[models.IndexItem]:
    """列出索引项。"""

    ensure_project_member(session, user_id, project_id)
    return session.scalars(
        select(models.IndexItem)
        .where(models.IndexItem.project_id == project_id)
        .order_by(models.IndexItem.created_at.desc())
    ).all()


def create_generate_task(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    artifact_type: str,
    data: GenerateTaskCreate,
) -> models.GenerationJob:
    """创建生成任务。"""

    ensure_project_member(session, user_id, project_id)
    job_type = GENERATE_JOB_TYPES.get(artifact_type)
    if job_type is None:
        raise NotFoundError("生成任务类型不存在")
    if data.provider_id is not None and session.get(models.AiProvider, data.provider_id) is None:
        raise NotFoundError("AI Provider 不存在")
    if data.model_id is not None and session.get(models.AiModel, data.model_id) is None:
        raise NotFoundError("AI 模型不存在")
    if (
        data.prompt_template_id is not None
        and session.get(models.PromptTemplate, data.prompt_template_id) is None
    ):
        raise NotFoundError("Prompt 模板不存在")
    run_generation_gate(session, user_id, project_id, artifact_type, data)
    title = data.title or {
        "generate_outline": "生成大纲",
        "generate_volume": "生成分卷设计",
        "generate_chapter_plan": "生成章节规划",
        "generate_blueprint": "生成蓝图",
        "generate_chapter": "生成章节",
    }[job_type]
    input_json = {
        **data.input_json,
        "artifact_type": artifact_type,
        "prompt_template_id": str(data.prompt_template_id) if data.prompt_template_id else None,
        "provider_id": str(data.provider_id) if data.provider_id else None,
        "model_id": str(data.model_id) if data.model_id else None,
    }
    job = models.GenerationJob(
        project_id=project_id,
        job_type=job_type,
        title=title,
        status="queued",
        phase="preparing",
        percent=0,
        input_json=input_json,
        payload_json={},
    )
    session.add(job)
    session.flush()
    return job


def list_generate_artifacts(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    artifact_type: str,
) -> Sequence[models.GeneratedContentMixin]:
    """列出项目内生成结果。"""

    ensure_project_member(session, user_id, project_id)
    model = get_generate_artifact_model(artifact_type)
    return session.scalars(
        select(model).where(model.project_id == project_id).order_by(model.created_at.desc())
    ).all()


def get_generate_artifact(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    artifact_type: str,
    artifact_id: UUID,
) -> models.GeneratedContentMixin:
    """读取生成结果。"""

    ensure_project_member(session, user_id, project_id)
    model = get_generate_artifact_model(artifact_type)
    artifact = session.scalar(
        select(model).where(model.project_id == project_id, model.id == artifact_id)
    )
    if artifact is None:
        raise NotFoundError("生成结果不存在")
    return artifact


def list_chapters(
    session: Session,
    user_id: UUID,
    project_id: UUID,
) -> Sequence[models.GeneratedChapter]:
    """列出项目内章节 metadata。"""

    ensure_project_member(session, user_id, project_id)
    return session.scalars(
        select(models.GeneratedChapter)
        .where(models.GeneratedChapter.project_id == project_id)
        .order_by(
            models.GeneratedChapter.chapter_index.asc(),
            models.GeneratedChapter.created_at.desc(),
        )
    ).all()


def get_chapter(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
) -> models.GeneratedChapter:
    """读取章节 metadata。"""

    ensure_project_member(session, user_id, project_id)
    chapter = session.scalar(
        select(models.GeneratedChapter).where(
            models.GeneratedChapter.project_id == project_id,
            models.GeneratedChapter.id == chapter_id,
        )
    )
    if chapter is None:
        raise NotFoundError("章节不存在")
    return chapter


def list_chapter_versions(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
) -> Sequence[models.ChapterVersion]:
    """列出章节版本 metadata。"""

    get_chapter(session, user_id, project_id, chapter_id)
    return session.scalars(
        select(models.ChapterVersion)
        .where(models.ChapterVersion.chapter_id == chapter_id)
        .order_by(models.ChapterVersion.version_number.desc())
    ).all()


def get_chapter_version(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
    version_id: UUID,
) -> models.ChapterVersion:
    """读取章节版本 metadata。"""

    get_chapter(session, user_id, project_id, chapter_id)
    version = session.scalar(
        select(models.ChapterVersion).where(
            models.ChapterVersion.chapter_id == chapter_id,
            models.ChapterVersion.id == version_id,
        )
    )
    if version is None:
        raise NotFoundError("章节版本不存在")
    return version


def _validate_generation_references(
    session: Session,
    prompt_template_id: UUID | None,
    provider_id: UUID | None,
    model_id: UUID | None,
) -> None:
    """校验生成引用资源。"""

    if provider_id is not None and session.get(models.AiProvider, provider_id) is None:
        raise NotFoundError("AI Provider 不存在")
    if model_id is not None and session.get(models.AiModel, model_id) is None:
        raise NotFoundError("AI 模型不存在")
    if (
        prompt_template_id is not None
        and session.get(models.PromptTemplate, prompt_template_id) is None
    ):
        raise NotFoundError("Prompt 模板不存在")


def _latest_chapter_version(
    session: Session, chapter_id: UUID
) -> models.ChapterVersion | None:
    """读取章节最新版本。"""

    return session.scalars(
        select(models.ChapterVersion)
        .where(models.ChapterVersion.chapter_id == chapter_id)
        .order_by(models.ChapterVersion.version_number.desc())
    ).first()


def create_chapter_generate_task(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
    data: ChapterGenerateCreate,
) -> models.GenerationJob:
    """创建章节正文生成任务。"""

    chapter = get_chapter(session, user_id, project_id, chapter_id)
    _validate_generation_references(
        session, data.prompt_template_id, data.provider_id, data.model_id
    )
    chapter_plan_id = data.chapter_plan_id or chapter.chapter_plan_id
    gate_input = {
        **data.input_json,
        "chapter_id": str(chapter.id),
        "chapter_plan_id": str(chapter_plan_id) if chapter_plan_id else None,
    }
    if data.context_id:
        get_context_package(session, user_id, project_id, data.context_id)
        gate_input["context_id"] = data.context_id
    run_generation_gate(
        session,
        user_id,
        project_id,
        "chapters",
        GenerateTaskCreate(
            title=data.title or chapter.title,
            prompt_template_id=data.prompt_template_id,
            provider_id=data.provider_id,
            model_id=data.model_id,
            input_json=gate_input,
        ),
    )
    job = models.GenerationJob(
        project_id=project_id,
        job_type=CHAPTER_BODY_JOB_TYPE,
        title=data.title or f"生成正文：{chapter.title}",
        status="queued",
        phase="preparing",
        percent=0,
        input_json={
            **gate_input,
            "chapter_id": str(chapter.id),
            "chapter_plan_id": str(chapter_plan_id) if chapter_plan_id else None,
            "chapter_index": chapter.chapter_index,
            "user_id": str(user_id),
            "auto_rewrite": data.auto_rewrite,
            "prompt_template_id": str(data.prompt_template_id) if data.prompt_template_id else None,
            "provider_id": str(data.provider_id) if data.provider_id else None,
            "model_id": str(data.model_id) if data.model_id else None,
        },
        payload_json={},
    )
    session.add(job)
    session.flush()
    return job


def create_chapter_rewrite_task(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
    data: ChapterRewriteCreate,
) -> models.GenerationJob:
    """创建章节 AutoRewrite 任务。"""

    chapter = get_chapter(session, user_id, project_id, chapter_id)
    _validate_generation_references(
        session, data.prompt_template_id, data.provider_id, data.model_id
    )
    if data.rewrite_type not in REWRITE_TYPES:
        raise ConflictError("改写类型无效")
    source_version = (
        get_chapter_version(session, user_id, project_id, chapter_id, data.source_version_id)
        if data.source_version_id
        else _latest_chapter_version(session, chapter.id)
    )
    if source_version is None:
        raise ConflictError("章节没有可改写版本")
    job = models.GenerationJob(
        project_id=project_id,
        job_type=CHAPTER_REWRITE_JOB_TYPE,
        title=f"AutoRewrite：{chapter.title}",
        status="queued",
        phase="preparing",
        percent=0,
        input_json={
            **data.input_json,
            "chapter_id": str(chapter.id),
            "source_version_id": str(source_version.id),
            "source_version_number": source_version.version_number,
            "user_id": str(user_id),
            "rewrite_type": data.rewrite_type,
            "prompt_template_id": str(data.prompt_template_id) if data.prompt_template_id else None,
            "provider_id": str(data.provider_id) if data.provider_id else None,
            "model_id": str(data.model_id) if data.model_id else None,
        },
        payload_json={},
    )
    session.add(job)
    session.flush()
    return job


def append_chapter_version_for_job(
    session: Session,
    job: models.GenerationJob,
    storage_key: str,
    content_hash: str,
    payload_json: dict[str, Any],
) -> models.ChapterVersion:
    """为章节任务追加版本并更新当前指针。"""

    chapter_id = _input_uuid(job.input_json or {}, "chapter_id")
    if chapter_id is None:
        raise ConflictError("章节任务缺少 chapter_id")
    chapter = session.scalar(
        select(models.GeneratedChapter).where(
            models.GeneratedChapter.project_id == job.project_id,
            models.GeneratedChapter.id == chapter_id,
        )
    )
    if chapter is None:
        raise NotFoundError("章节不存在")
    latest = _latest_chapter_version(session, chapter.id)
    version_number = 1 if latest is None else latest.version_number + 1
    version = models.ChapterVersion(
        chapter_id=chapter.id,
        version_number=version_number,
        storage_key=storage_key,
        content_hash=content_hash,
        payload_json=payload_json,
    )
    chapter.status = "succeeded"
    chapter.storage_key = storage_key
    chapter.content_hash = content_hash
    chapter.payload_json = payload_json
    session.add(version)
    session.flush()
    return version


def restore_chapter_version(
    session: Session,
    user_id: UUID,
    project_id: UUID,
    chapter_id: UUID,
    version_id: UUID,
) -> models.GeneratedChapter:
    """恢复章节到历史版本 metadata。"""

    chapter = get_chapter(session, user_id, project_id, chapter_id)
    version = get_chapter_version(session, user_id, project_id, chapter_id, version_id)
    chapter.storage_key = version.storage_key
    chapter.content_hash = version.content_hash
    chapter.payload_json = {
        **version.payload_json,
        "restored_from_version_id": str(version.id),
        "restored_from_version_number": version.version_number,
    }
    chapter.status = "succeeded"
    session.flush()
    return chapter


def record_chapter_generation_validation(
    session: Session,
    project_id: UUID,
    chapter_id: UUID,
    check_type: str,
    result_status: str,
    severity: str,
    message: str,
    payload_json: dict[str, Any] | None = None,
) -> models.ValidationResult:
    """记录章节生成后校验结果。"""

    return _record_validation_result(
        session,
        project_id,
        target_type="chapter",
        target_id=chapter_id,
        check_type=check_type,
        result_status=result_status,
        severity=severity,
        message=message,
        payload_json=payload_json,
    )


def record_usage_for_chapter_job(
    session: Session,
    job: models.GenerationJob,
    payload_json: dict[str, Any],
) -> models.UsageRecord:
    """记录章节生成或改写 usage。"""

    input_json = job.input_json or {}
    usage_payload = payload_json.get("usage", {})
    provider_id = _input_uuid(input_json, "provider_id")
    model_id = _input_uuid(input_json, "model_id")
    user_id = _input_uuid(input_json, "user_id")
    if user_id is None:
        raise ConflictError("章节任务缺少 user_id")
    usage = models.UsageRecord(
        user_id=user_id,
        project_id=job.project_id,
        provider_id=provider_id,
        model_id=model_id,
        prompt_tokens=int(usage_payload.get("prompt_tokens", 0)),
        completion_tokens=int(usage_payload.get("completion_tokens", 0)),
        total_tokens=int(usage_payload.get("total_tokens", 0)),
        duration_ms=int(usage_payload.get("duration_ms", 0)),
        status="succeeded",
        purpose=job.job_type,
        payload_json={"job_id": str(job.id), "chapter_id": input_json.get("chapter_id")},
    )
    session.add(usage)
    session.flush()
    return usage


def create_generated_result_for_job(
    session: Session,
    job: models.GenerationJob,
    storage_key: str,
    content_hash: str,
    payload_json: dict[str, Any],
) -> models.GeneratedContentMixin | models.GeneratedChapter:
    """为生成任务写入结果 metadata。"""

    input_json = job.input_json or {}
    common = {
        "project_id": job.project_id,
        "title": job.title,
        "status": "succeeded",
        "storage_key": storage_key,
        "content_hash": content_hash,
        "payload_json": payload_json,
    }
    artifact: models.GeneratedContentMixin | models.GeneratedChapter
    if job.job_type == "generate_outline":
        artifact = models.Outline(**common)
    elif job.job_type == "generate_volume":
        artifact = models.VolumeDesign(
            **common,
            outline_id=_input_uuid(input_json, "outline_id"),
            volume_index=int(input_json.get("volume_index", 1)),
        )
    elif job.job_type == "generate_chapter_plan":
        artifact = models.ChapterPlan(
            **common,
            volume_id=_input_uuid(input_json, "volume_id"),
            chapter_index=int(input_json.get("chapter_index", 1)),
        )
    elif job.job_type == "generate_blueprint":
        artifact = models.Blueprint(
            **common,
            blueprint_type=str(input_json.get("blueprint_type", "short")),
        )
    elif job.job_type == "generate_chapter":
        artifact = models.GeneratedChapter(
            **common,
            chapter_plan_id=_input_uuid(input_json, "chapter_plan_id"),
            chapter_index=int(input_json.get("chapter_index", 1)),
        )
        session.add(artifact)
        session.flush()
        version = models.ChapterVersion(
            chapter_id=artifact.id,
            version_number=1,
            storage_key=storage_key,
            content_hash=content_hash,
            payload_json=payload_json,
        )
        session.add(version)
        session.flush()
        return artifact
    else:
        raise ConflictError("生成任务类型无效")
    session.add(artifact)
    session.flush()
    return artifact


def _tool_result_payload(result: models.ToolResult) -> dict[str, Any]:
    """转换 Tool result 为 payload。"""

    return {
        "id": str(result.id),
        "tool_call_id": str(result.tool_call_id),
        "status": result.status,
        "result_json": result.result_json,
        "error_message": result.error_message,
        "payload_json": result.payload_json,
        "created_at": result.created_at.isoformat() if result.created_at else None,
    }


def get_agent_run_for_user(session: Session, user_id: UUID, run_id: UUID) -> models.AgentRun:
    """按用户作用域读取 Agent run。"""

    run = session.scalar(
        select(models.AgentRun)
        .join(models.ProjectMember, models.ProjectMember.project_id == models.AgentRun.project_id)
        .where(models.ProjectMember.user_id == user_id, models.AgentRun.id == run_id)
    )
    if run is None:
        raise NotFoundError("Agent run 不存在或无权访问")
    return run


def create_agent_run(session: Session, user_id: UUID, data: AgentRunCreate) -> models.AgentRun:
    """创建 Agent run。"""

    ensure_project_member(session, user_id, data.project_id)
    run = models.AgentRun(
        user_id=user_id,
        project_id=data.project_id,
        title=data.title,
        mode=data.mode,
        status="queued",
        phase="preparing",
        percent=0,
        input_json=data.input_json,
        payload_json={},
    )
    session.add(run)
    session.flush()
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="thinking",
            phase="preparing",
            percent=0,
            message="Agent run 已创建",
            payload_json={"mode": run.mode},
        ),
    )
    return run


def list_agent_runs(
    session: Session,
    user_id: UUID,
    project_id: UUID | None = None,
) -> Sequence[models.AgentRun]:
    """列出当前用户可访问 Agent run。"""

    get_user(session, user_id)
    statement = (
        select(models.AgentRun)
        .join(models.ProjectMember, models.ProjectMember.project_id == models.AgentRun.project_id)
        .where(models.ProjectMember.user_id == user_id)
        .order_by(models.AgentRun.created_at.desc())
    )
    if project_id is not None:
        ensure_project_member(session, user_id, project_id)
        statement = statement.where(models.AgentRun.project_id == project_id)
    return session.scalars(statement).all()


def update_agent_run_progress(
    session: Session,
    run_id: UUID,
    status: str,
    phase: str,
    percent: int,
    error_message: str | None = None,
    result_json: dict[str, Any] | None = None,
) -> models.AgentRun:
    """更新 Agent run 状态与进度。"""

    if status not in AGENT_STATUSES:
        raise ConflictError("Agent run 状态无效")
    if phase not in AGENT_PHASES:
        raise ConflictError("Agent run 阶段无效")
    run = session.get(models.AgentRun, run_id)
    if run is None:
        raise NotFoundError("Agent run 不存在")
    run.status = status
    run.phase = phase
    run.percent = max(0, min(100, percent))
    if error_message is not None:
        run.error_message = error_message
    if result_json is not None:
        run.result_json = result_json
    session.flush()
    return run


def cancel_agent_run(session: Session, user_id: UUID, run_id: UUID) -> models.AgentRun:
    """标记 Agent run 请求取消。"""

    run = get_agent_run_for_user(session, user_id, run_id)
    if run.status in AGENT_TERMINAL_STATUSES:
        return run
    run.payload_json = {**run.payload_json, "cancel_requested": True}
    run.status = "cancelled" if run.status == "queued" else run.status
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="warning",
            phase="cancelled" if run.status == "cancelled" else run.phase,
            percent=run.percent,
            message="Agent run 已设置取消标记",
            payload_json={},
        ),
    )
    session.flush()
    return run


def append_agent_message(
    session: Session,
    user_id: UUID,
    run_id: UUID,
    data: AgentMessageCreate,
) -> models.AgentMessage:
    """追加 Agent 消息。"""

    run = get_agent_run_for_user(session, user_id, run_id)
    message = models.AgentMessage(
        run_id=run.id,
        role=data.role,
        content=data.content,
        payload_json=data.payload_json,
    )
    session.add(message)
    session.flush()
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="message",
            phase=run.phase,
            percent=run.percent,
            message=data.content[:240],
            payload_json={"role": data.role, "content": data.content},
        ),
    )
    preview = parse_agent_tool_preview(session, run, data.content)
    if preview is not None:
        run.status = "waiting_confirm"
        run.phase = "waiting_confirm"
        run.percent = max(run.percent, 60)
    session.flush()
    return message


def append_agent_event(
    session: Session,
    run_id: UUID,
    data: AgentEventCreate,
) -> models.AgentEvent:
    """追加 Agent 事件。"""

    if data.event_type not in AGENT_EVENT_TYPES:
        raise ConflictError("Agent 事件类型无效")
    if data.phase not in AGENT_PHASES:
        raise ConflictError("Agent 阶段无效")
    event = models.AgentEvent(
        run_id=run_id,
        event_type=data.event_type,
        phase=data.phase,
        percent=data.percent,
        message=data.message,
        payload_json=data.payload_json,
    )
    session.add(event)
    session.flush()
    return event


def list_agent_events_for_user(
    session: Session,
    user_id: UUID,
    run_id: UUID,
) -> Sequence[models.AgentEvent]:
    """列出当前用户可访问 Agent 事件。"""

    get_agent_run_for_user(session, user_id, run_id)
    return session.scalars(
        select(models.AgentEvent)
        .where(models.AgentEvent.run_id == run_id)
        .order_by(models.AgentEvent.created_at.asc())
    ).all()


def list_agent_messages_for_user(
    session: Session,
    user_id: UUID,
    run_id: UUID,
) -> Sequence[models.AgentMessage]:
    """列出当前用户可访问 Agent 消息。"""

    get_agent_run_for_user(session, user_id, run_id)
    return session.scalars(
        select(models.AgentMessage)
        .where(models.AgentMessage.run_id == run_id)
        .order_by(models.AgentMessage.created_at.asc())
    ).all()


def list_tool_calls_for_run(
    session: Session,
    user_id: UUID,
    run_id: UUID,
) -> Sequence[models.ToolCall]:
    """列出 Agent run 的 tool call。"""

    run = get_agent_run_for_user(session, user_id, run_id)
    return session.scalars(
        select(models.ToolCall)
        .where(models.ToolCall.run_id == run.id)
        .order_by(models.ToolCall.created_at.asc())
    ).all()


def list_tool_results(session: Session, tool_call_id: UUID) -> Sequence[models.ToolResult]:
    """列出 Tool call 结果。"""

    return session.scalars(
        select(models.ToolResult)
        .where(models.ToolResult.tool_call_id == tool_call_id)
        .order_by(models.ToolResult.created_at.asc())
    ).all()


def _read_tool_result(
    session: Session,
    project_id: UUID,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """执行只读工具。"""

    if tool_name == "project.summary":
        project = session.get(models.Project, project_id)
        if project is None:
            raise NotFoundError("项目不存在")
        source = _context_source_payload(session, project_id)
        validation_count = len(
            session.scalars(
                select(models.ValidationResult).where(
                    models.ValidationResult.project_id == project_id
                )
            ).all()
        )
        return {
            "project": {"id": str(project.id), "name": project.name},
            "design_entity_count": sum(len(items) for items in source["design_entities"].values()),
            "chapter_plan_count": len(source["chapter_plans"]),
            "chapter_count": len(source["chapters"]),
            "validation_count": validation_count,
        }
    if tool_name == "design.list":
        entity_type = str(arguments.get("entity_type", "world-rules"))
        model = get_design_entity_model(entity_type)
        entities = session.scalars(
            select(model).where(model.project_id == project_id).order_by(model.created_at.desc())
        ).all()
        return {
            "entity_type": entity_type,
            "items": [
                {
                    "id": str(entity.id),
                    "name": entity.name,
                    "description": entity.description,
                    "payload_json": entity.payload_json,
                }
                for entity in entities
            ],
        }
    if tool_name == "chapter.list":
        chapters = session.scalars(
            select(models.GeneratedChapter)
            .where(models.GeneratedChapter.project_id == project_id)
            .order_by(models.GeneratedChapter.chapter_index.asc())
        ).all()
        items = []
        for chapter in chapters:
            version_count = len(
                session.scalars(
                    select(models.ChapterVersion).where(
                        models.ChapterVersion.chapter_id == chapter.id
                    )
                ).all()
            )
            items.append(
                {
                    "id": str(chapter.id),
                    "title": chapter.title,
                    "chapter_index": chapter.chapter_index,
                    "storage_key": chapter.storage_key,
                    "content_hash": chapter.content_hash,
                    "version_count": version_count,
                    "payload_json": chapter.payload_json,
                }
            )
        return {"items": items}
    if tool_name == "validation.list":
        results = session.scalars(
            select(models.ValidationResult)
            .where(models.ValidationResult.project_id == project_id)
            .order_by(models.ValidationResult.created_at.desc())
        ).all()
        return {
            "items": [
                {
                    "id": str(result.id),
                    "target_type": result.target_type,
                    "target_id": str(result.target_id) if result.target_id else None,
                    "check_type": result.check_type,
                    "status": result.status,
                    "severity": result.severity,
                    "message": result.message,
                }
                for result in results
            ]
        }
    raise NotFoundError("Agent 工具不存在")


def _write_tool_preview(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """生成写工具预览。"""

    if tool_name == "design.create":
        entity_type = str(arguments.get("entity_type", ""))
        if entity_type not in DESIGN_ENTITY_MODELS:
            raise NotFoundError("设计实体类型不存在")
        name = str(arguments.get("name", "")).strip()
        if not name:
            raise ConflictError("设计实体名称不能为空")
        return {
            "action": "create",
            "entity_type": entity_type,
            "summary": f"将创建 {entity_type}：{name}",
            "changes": {
                "name": name,
                "description": arguments.get("description"),
                "payload_json": arguments.get("payload_json") or {},
            },
        }
    if tool_name == "design.update":
        entity_type = str(arguments.get("entity_type", ""))
        entity_id = arguments.get("entity_id")
        if entity_type not in DESIGN_ENTITY_MODELS:
            raise NotFoundError("设计实体类型不存在")
        if entity_id is None:
            raise ConflictError("设计实体 ID 不能为空")
        changes = {
            key: value
            for key, value in {
                "name": arguments.get("name"),
                "description": arguments.get("description"),
                "payload_json": arguments.get("payload_json"),
            }.items()
            if value is not None
        }
        if not changes:
            raise ConflictError("设计实体更新内容不能为空")
        return {
            "action": "update",
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "summary": f"将更新 {entity_type}：{entity_id}",
            "changes": changes,
        }
    raise NotFoundError("Agent 工具不存在")


def create_tool_call_preview(
    session: Session,
    run: models.AgentRun,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    payload_json: dict[str, Any] | None = None,
) -> models.ToolCall:
    """创建 tool call preview 或执行只读工具。"""

    resolved_arguments = arguments or {}
    if tool_name in READ_TOOL_NAMES:
        result_json = _read_tool_result(session, run.project_id, tool_name, resolved_arguments)
        tool_call = models.ToolCall(
            run_id=run.id,
            user_id=run.user_id,
            project_id=run.project_id,
            tool_name=tool_name,
            tool_type="read",
            status="applied",
            arguments_json=resolved_arguments,
            preview_json={"summary": "只读工具已执行"},
            payload_json=payload_json or {},
        )
        session.add(tool_call)
        session.flush()
        append_tool_result(session, tool_call.id, "succeeded", result_json)
        append_agent_event(
            session,
            run.id,
            AgentEventCreate(
                event_type="tool_result",
                phase=run.phase,
                percent=run.percent,
                message=f"只读工具 {tool_name} 已完成",
                payload_json={"tool_call_id": str(tool_call.id), "result": result_json},
            ),
        )
        return tool_call
    if tool_name in WRITE_TOOL_NAMES:
        preview_json = _write_tool_preview(tool_name, resolved_arguments)
        tool_call = models.ToolCall(
            run_id=run.id,
            user_id=run.user_id,
            project_id=run.project_id,
            tool_name=tool_name,
            tool_type="write",
            status="waiting_confirm",
            arguments_json=resolved_arguments,
            preview_json=preview_json,
            payload_json=payload_json or {},
        )
        session.add(tool_call)
        run.status = "waiting_confirm"
        run.phase = "waiting_confirm"
        run.percent = max(run.percent, 60)
        session.flush()
        append_agent_event(
            session,
            run.id,
            AgentEventCreate(
                event_type="tool_call",
                phase="waiting_confirm",
                percent=run.percent,
                message=preview_json["summary"],
                payload_json={
                    "tool_call_id": str(tool_call.id),
                    "tool_name": tool_name,
                    "preview": preview_json,
                    "status": tool_call.status,
                },
            ),
        )
        return tool_call
    raise NotFoundError("Agent 工具不存在")


def append_tool_result(
    session: Session,
    tool_call_id: UUID,
    status: str,
    result_json: dict[str, Any] | None = None,
    error_message: str | None = None,
    payload_json: dict[str, Any] | None = None,
) -> models.ToolResult:
    """追加 Tool result。"""

    result = models.ToolResult(
        tool_call_id=tool_call_id,
        status=status,
        result_json=result_json or {},
        error_message=error_message,
        payload_json=payload_json or {},
    )
    session.add(result)
    session.flush()
    return result


def get_tool_call_for_user(
    session: Session,
    user_id: UUID,
    run_id: UUID,
    tool_call_id: UUID,
) -> models.ToolCall:
    """按用户作用域读取 Tool call。"""

    run = get_agent_run_for_user(session, user_id, run_id)
    tool_call = session.scalar(
        select(models.ToolCall).where(
            models.ToolCall.id == tool_call_id,
            models.ToolCall.run_id == run.id,
            models.ToolCall.user_id == user_id,
            models.ToolCall.project_id == run.project_id,
        )
    )
    if tool_call is None:
        raise NotFoundError("Tool call 不存在或无权访问")
    return tool_call


def apply_agent_tool_call(
    session: Session,
    user_id: UUID,
    run_id: UUID,
    tool_call_id: UUID,
    data: ToolDecisionRequest,
) -> models.ToolCall:
    """确认并应用写工具。"""

    tool_call = get_tool_call_for_user(session, user_id, run_id, tool_call_id)
    if tool_call.tool_type != "write":
        raise ConflictError("只读工具不需要确认")
    if tool_call.status != "waiting_confirm":
        raise ConflictError("Tool call 状态不可确认")
    run = session.get(models.AgentRun, run_id)
    if run is None:
        raise NotFoundError("Agent run 不存在")
    ensure_project_member(session, user_id, tool_call.project_id)
    arguments = tool_call.arguments_json or {}
    if tool_call.tool_name == "design.create":
        entity = create_design_entity(
            session,
            user_id,
            tool_call.project_id,
            str(arguments["entity_type"]),
            DesignEntityCreate(
                name=str(arguments["name"]),
                description=arguments.get("description"),
                payload_json=arguments.get("payload_json") or {},
            ),
        )
        result_json = {"entity_id": str(entity.id), "entity_type": arguments["entity_type"]}
    elif tool_call.tool_name == "design.update":
        entity = update_design_entity(
            session,
            user_id,
            tool_call.project_id,
            str(arguments["entity_type"]),
            UUID(str(arguments["entity_id"])),
            DesignEntityUpdate(
                name=arguments.get("name"),
                description=arguments.get("description"),
                payload_json=arguments.get("payload_json"),
            ),
        )
        result_json = {"entity_id": str(entity.id), "entity_type": arguments["entity_type"]}
    else:
        raise NotFoundError("Agent 工具不存在")
    tool_call.status = "applied"
    tool_call.decision_json = {
        "decision": "confirmed",
        "comment": data.comment,
        "payload_json": data.payload_json,
    }
    result = append_tool_result(session, tool_call.id, "succeeded", result_json)
    run.status = "succeeded"
    run.phase = "done"
    run.percent = 100
    run.result_json = {"tool_call_id": str(tool_call.id), "tool_result": result_json}
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="tool_result",
            phase="done",
            percent=100,
            message="Tool call 已确认并应用",
            payload_json={
                "tool_call_id": str(tool_call.id),
                "result": _tool_result_payload(result),
            },
        ),
    )
    session.flush()
    return tool_call


def reject_tool_call(
    session: Session,
    user_id: UUID,
    run_id: UUID,
    tool_call_id: UUID,
    data: ToolDecisionRequest,
) -> models.ToolCall:
    """拒绝写工具。"""

    tool_call = get_tool_call_for_user(session, user_id, run_id, tool_call_id)
    if tool_call.status != "waiting_confirm":
        raise ConflictError("Tool call 状态不可拒绝")
    run = session.get(models.AgentRun, run_id)
    if run is None:
        raise NotFoundError("Agent run 不存在")
    tool_call.status = "rejected"
    tool_call.decision_json = {
        "decision": "rejected",
        "comment": data.comment,
        "payload_json": data.payload_json,
    }
    run.status = "succeeded"
    run.phase = "done"
    run.percent = 100
    run.result_json = {"tool_call_id": str(tool_call.id), "decision": "rejected"}
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="warning",
            phase="done",
            percent=100,
            message="Tool call 已拒绝，未执行写入",
            payload_json={"tool_call_id": str(tool_call.id)},
        ),
    )
    session.flush()
    return tool_call


def parse_agent_tool_preview(
    session: Session,
    run: models.AgentRun,
    content: str,
) -> models.ToolCall | None:
    """解析 XML fallback 或 CHANGES 为受控 preview。"""

    match = re.search(
        r'<tool_call\s+name="([^"]+)">\s*(.*?)\s*</tool_call>',
        content,
        flags=re.DOTALL,
    )
    if match:
        tool_name = match.group(1)
        try:
            arguments = json.loads(match.group(2))
        except json.JSONDecodeError as exc:
            append_agent_event(
                session,
                run.id,
                AgentEventCreate(
                    event_type="warning",
                    phase=run.phase,
                    percent=run.percent,
                    message="XML fallback 参数不是合法 JSON",
                    payload_json={"error": str(exc)},
                ),
            )
            return None
        return create_tool_call_preview(
            session,
            run,
            tool_name,
            cast(dict[str, Any], arguments),
            {"source": "xml_fallback"},
        )
    changes_index = content.find("CHANGES")
    if changes_index >= 0:
        payload_text = content[changes_index + len("CHANGES") :].strip()
        try:
            payload = json.loads(payload_text)
        except json.JSONDecodeError as exc:
            append_agent_event(
                session,
                run.id,
                AgentEventCreate(
                    event_type="warning",
                    phase=run.phase,
                    percent=run.percent,
                    message="CHANGES payload 不是合法 JSON",
                    payload_json={"error": str(exc)},
                ),
            )
            return None
        return create_tool_call_preview(
            session,
            run,
            str(payload.get("tool_name")),
            cast(dict[str, Any], payload.get("arguments") or {}),
            {"source": "changes", "summary": payload.get("summary")},
        )
    return None


def run_agent_read_cycle(session: Session, run_id: UUID) -> models.AgentRun:
    """执行首版 Agent 只读与 preview 周期。"""

    run = session.get(models.AgentRun, run_id)
    if run is None:
        raise NotFoundError("Agent run 不存在")
    if run.payload_json.get("cancel_requested"):
        run.status = "cancelled"
        run.phase = "cancelled"
        append_agent_event(
            session,
            run.id,
            AgentEventCreate(
                event_type="warning",
                phase="cancelled",
                percent=run.percent,
                message="Agent run 已取消",
                payload_json={},
            ),
        )
        session.flush()
        return run
    update_agent_run_progress(session, run.id, "running", "reading", 25)
    append_agent_event(
        session,
        run.id,
        AgentEventCreate(
            event_type="thinking",
            phase="reading",
            percent=25,
            message="读取项目摘要",
            payload_json={},
        ),
    )
    create_tool_call_preview(session, run, "project.summary", {}, {"source": "runtime"})
    message = session.scalars(
        select(models.AgentMessage)
        .where(models.AgentMessage.run_id == run.id)
        .order_by(models.AgentMessage.created_at.desc())
    ).first()
    if message is not None:
        parse_agent_tool_preview(session, run, message.content)
    if run.status == "waiting_confirm":
        append_agent_event(
            session,
            run.id,
            AgentEventCreate(
                event_type="thinking",
                phase="waiting_confirm",
                percent=run.percent,
                message="等待用户确认写工具 preview",
                payload_json={},
            ),
        )
    else:
        result_json = {"summary": "Agent run 已完成首轮只读分析"}
        update_agent_run_progress(
            session,
            run.id,
            "succeeded",
            "done",
            100,
            result_json=result_json,
        )
        append_agent_event(
            session,
            run.id,
            AgentEventCreate(
                event_type="done",
                phase="done",
                percent=100,
                message="Agent run 已完成",
                payload_json={"result": result_json},
            ),
        )
    session.flush()
    return run


def create_task(session: Session, user_id: UUID, data: TaskCreate) -> models.GenerationJob:
    """创建后台任务。"""

    ensure_project_member(session, user_id, data.project_id)
    job = models.GenerationJob(
        project_id=data.project_id,
        job_type=data.job_type,
        title=data.title,
        status="queued",
        phase="preparing",
        percent=0,
        input_json=data.input_json,
        payload_json={},
    )
    session.add(job)
    session.flush()
    return job


def list_tasks_for_user(
    session: Session,
    user_id: UUID,
    project_id: UUID | None = None,
) -> Sequence[models.GenerationJob]:
    """列出当前用户可访问任务。"""

    get_user(session, user_id)
    statement = (
        select(models.GenerationJob)
        .join(
            models.ProjectMember,
            models.ProjectMember.project_id == models.GenerationJob.project_id,
        )
        .where(models.ProjectMember.user_id == user_id)
        .order_by(models.GenerationJob.created_at.desc())
    )
    if project_id is not None:
        ensure_project_member(session, user_id, project_id)
        statement = statement.where(models.GenerationJob.project_id == project_id)
    return session.scalars(statement).all()


def get_task_for_user(session: Session, user_id: UUID, job_id: UUID) -> models.GenerationJob:
    """按用户作用域读取任务。"""

    job = session.scalar(
        select(models.GenerationJob)
        .join(
            models.ProjectMember,
            models.ProjectMember.project_id == models.GenerationJob.project_id,
        )
        .where(models.ProjectMember.user_id == user_id, models.GenerationJob.id == job_id)
    )
    if job is None:
        raise NotFoundError("任务不存在或无权访问")
    return job


def list_task_events_for_user(
    session: Session,
    user_id: UUID,
    job_id: UUID,
) -> Sequence[models.GenerationEvent]:
    """列出当前用户可访问任务事件。"""

    get_task_for_user(session, user_id, job_id)
    return session.scalars(
        select(models.GenerationEvent)
        .where(models.GenerationEvent.job_id == job_id)
        .order_by(models.GenerationEvent.created_at.asc())
    ).all()


def append_task_event(
    session: Session,
    job_id: UUID,
    data: TaskEventCreate,
) -> models.GenerationEvent:
    """追加任务事件。"""

    if data.event_type not in TASK_EVENT_TYPES:
        raise ConflictError("任务事件类型无效")
    if data.phase not in TASK_PHASES:
        raise ConflictError("任务阶段无效")
    event = models.GenerationEvent(
        job_id=job_id,
        event_type=data.event_type,
        phase=data.phase,
        percent=data.percent,
        message=data.message,
        payload_json=data.payload_json,
    )
    session.add(event)
    session.flush()
    return event


def update_task_progress(
    session: Session,
    job_id: UUID,
    status: str,
    phase: str,
    percent: int,
    error_message: str | None = None,
    result_json: dict[str, Any] | None = None,
) -> models.GenerationJob:
    """更新任务状态与进度。"""

    if status not in TASK_STATUSES:
        raise ConflictError("任务状态无效")
    if phase not in TASK_PHASES:
        raise ConflictError("任务阶段无效")
    job = session.get(models.GenerationJob, job_id)
    if job is None:
        raise NotFoundError("任务不存在")
    job.status = status
    job.phase = phase
    job.percent = max(0, min(100, percent))
    if error_message is not None:
        job.error_message = error_message
    if result_json is not None:
        job.result_json = result_json
    session.flush()
    return job


def set_task_celery_id(session: Session, job_id: UUID, celery_task_id: str) -> models.GenerationJob:
    """记录 Celery task id。"""

    job = session.get(models.GenerationJob, job_id)
    if job is None:
        raise NotFoundError("任务不存在")
    job.celery_task_id = celery_task_id
    session.flush()
    return job


def mark_task_cancel_requested(
    session: Session, user_id: UUID, job_id: UUID
) -> models.GenerationJob:
    """标记任务请求取消。"""

    job = get_task_for_user(session, user_id, job_id)
    if job.status in TASK_TERMINAL_STATUSES:
        return job
    job.payload_json = {**job.payload_json, "cancel_requested": True}
    session.flush()
    return job


def prepare_task_retry(session: Session, user_id: UUID, job_id: UUID) -> models.GenerationJob:
    """准备任务重试。"""

    job = get_task_for_user(session, user_id, job_id)
    if job.status not in {"failed", "cancelled"}:
        raise ConflictError("只有失败或已取消任务可以重试")
    job.status = "retrying"
    job.phase = "preparing"
    job.percent = 0
    job.error_message = None
    job.payload_json = {**job.payload_json, "cancel_requested": False}
    session.flush()
    return job
