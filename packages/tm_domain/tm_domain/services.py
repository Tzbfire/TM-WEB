"""领域服务。"""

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
    AiApiKeyCreate,
    AiModelCreate,
    AiProviderCreate,
    AiProviderUpdate,
    DesignEntityCreate,
    DesignEntityUpdate,
    GenerateTaskCreate,
    ProjectCreate,
    PromptTemplateUpdate,
    PromptTestRunCreate,
    PromptVersionCreate,
    TaskCreate,
    TaskEventCreate,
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
