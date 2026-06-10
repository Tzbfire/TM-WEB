"""上下文包 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import ContextPackageCreate, ContextPackageRead

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import services

router = APIRouter(prefix="/projects/{project_id}/context/packages", tags=["context"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("", response_model=ContextPackageRead, status_code=status.HTTP_201_CREATED)
def create_context_package(
    project_id: UUID,
    data: ContextPackageCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ContextPackageRead:
    """创建或复用上下文包。"""

    try:
        package = services.build_context_package(session, user_id, project_id, data)
        return ContextPackageRead.model_validate(package)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("", response_model=list[ContextPackageRead])
def list_context_packages(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[ContextPackageRead]:
    """列出上下文包。"""

    try:
        return [
            ContextPackageRead.model_validate(package)
            for package in services.list_context_packages(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{context_id}", response_model=ContextPackageRead)
def get_context_package(
    project_id: UUID,
    context_id: str,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ContextPackageRead:
    """读取上下文包。"""

    try:
        package = services.get_context_package(session, user_id, project_id, context_id)
        return ContextPackageRead.model_validate(package)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
