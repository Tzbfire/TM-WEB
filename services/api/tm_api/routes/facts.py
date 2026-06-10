"""事实快照 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import FactSnapshotCreate, FactSnapshotRead

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import services

router = APIRouter(prefix="/projects/{project_id}/facts/snapshots", tags=["facts"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("", response_model=FactSnapshotRead, status_code=status.HTTP_201_CREATED)
def create_fact_snapshot(
    project_id: UUID,
    data: FactSnapshotCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> FactSnapshotRead:
    """创建事实快照。"""

    try:
        snapshot = services.create_fact_snapshot(session, user_id, project_id, data)
        return FactSnapshotRead.model_validate(snapshot)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("", response_model=list[FactSnapshotRead])
def list_fact_snapshots(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[FactSnapshotRead]:
    """列出事实快照。"""

    try:
        return [
            FactSnapshotRead.model_validate(snapshot)
            for snapshot in services.list_fact_snapshots(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
