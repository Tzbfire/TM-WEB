"""领域服务。"""

from collections.abc import Sequence
from typing import Any, TypeVar, cast
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from tm_domain import models
from tm_domain.schemas import DesignEntityCreate, DesignEntityUpdate, ProjectCreate, UserCreate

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
