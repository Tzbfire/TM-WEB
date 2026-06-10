"""领域服务。"""

from collections.abc import Sequence
from typing import Any, TypeVar, cast
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from tm_domain import models
from tm_domain.schemas import (
    DesignEntityCreate,
    DesignEntityUpdate,
    ProjectCreate,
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
) -> Sequence[models.ProjectEntityMixin]:
    """列出项目内设计实体。"""

    ensure_project_member(session, user_id, project_id)
    model = get_design_entity_model(entity_type)
    return session.scalars(
        select(model).where(model.project_id == project_id).order_by(model.created_at.desc())
    ).all()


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
