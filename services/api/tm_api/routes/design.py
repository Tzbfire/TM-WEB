"""设计实体 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from tm_domain.schemas import DesignEntityCreate, DesignEntityRead, DesignEntityUpdate

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import services

router = APIRouter(prefix="/projects/{project_id}/design/{entity_type}", tags=["design"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("", response_model=list[DesignEntityRead])
def list_design_entities(
    project_id: UUID,
    entity_type: str,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    search: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    tag: Annotated[str | None, Query()] = None,
) -> list[DesignEntityRead]:
    """列出设计实体。"""

    try:
        return [
            DesignEntityRead.model_validate(entity)
            for entity in services.list_design_entities(
                session, user_id, project_id, entity_type, search, category, tag
            )
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("", response_model=DesignEntityRead, status_code=status.HTTP_201_CREATED)
def create_design_entity(
    project_id: UUID,
    entity_type: str,
    data: DesignEntityCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> DesignEntityRead:
    """创建设计实体。"""

    try:
        return DesignEntityRead.model_validate(
            services.create_design_entity(session, user_id, project_id, entity_type, data)
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{entity_id}", response_model=DesignEntityRead)
def get_design_entity(
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> DesignEntityRead:
    """读取设计实体。"""

    try:
        return DesignEntityRead.model_validate(
            services.get_design_entity(session, user_id, project_id, entity_type, entity_id)
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.patch("/{entity_id}", response_model=DesignEntityRead)
def update_design_entity(
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
    data: DesignEntityUpdate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> DesignEntityRead:
    """更新设计实体。"""

    try:
        return DesignEntityRead.model_validate(
            services.update_design_entity(
                session, user_id, project_id, entity_type, entity_id, data
            )
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_design_entity(
    project_id: UUID,
    entity_type: str,
    entity_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> Response:
    """删除设计实体。"""

    try:
        services.delete_design_entity(session, user_id, project_id, entity_type, entity_id)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
