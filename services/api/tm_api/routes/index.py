"""索引 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import IndexItemRead, TaskRead
from tm_worker.tasks import run_index_rebuild_job

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import models, services

router = APIRouter(prefix="/projects/{project_id}/index", tags=["index"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def _enqueue_job(session: Session, job: models.GenerationJob) -> None:
    """提交索引重建 Celery 任务。"""

    async_result = run_index_rebuild_job.delay(str(job.id))
    services.set_task_celery_id(session, job.id, str(async_result.id))


@router.post("/rebuild", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def rebuild_index(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """创建索引重建后台任务。"""

    try:
        job = services.create_index_rebuild_task(session, user_id, project_id)
        _enqueue_job(session, job)
        return TaskRead.model_validate(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/items", response_model=list[IndexItemRead])
def list_index_items(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[IndexItemRead]:
    """列出索引项。"""

    try:
        return [
            IndexItemRead.model_validate(item)
            for item in services.list_index_items(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
