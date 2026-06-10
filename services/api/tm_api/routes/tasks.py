"""任务 API。"""

import json
from collections.abc import Iterator
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from tm_domain.schemas import TaskActionResult, TaskCreate, TaskRead
from tm_shared.config import Settings
from tm_shared.redis import create_redis_client, task_cancel_key, task_event_stream_key
from tm_worker.tasks import run_demo_generation_job, run_generation_job, run_index_rebuild_job

from tm_api.deps import provide_current_user_id, provide_db_session, provide_settings
from tm_domain import models, services

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def _event_payload(event: models.GenerationEvent) -> dict[str, Any]:
    """转换任务事件为前端事件协议。"""

    return {
        "id": str(event.id),
        "job_id": str(event.job_id),
        "type": event.event_type,
        "event_type": event.event_type,
        "phase": event.phase,
        "percent": event.percent,
        "message": event.message,
        "payload": event.payload_json,
        "payload_json": event.payload_json,
        "created_at": event.created_at.isoformat(),
    }


def _task_read(job: models.GenerationJob) -> TaskRead:
    """转换任务响应。"""

    return TaskRead.model_validate(job)


def _enqueue_job(session: Session, job: models.GenerationJob) -> None:
    """提交 Celery 任务并记录 task id。"""

    if job.job_type == "demo_generation":
        async_result = run_demo_generation_job.delay(str(job.id))
    elif (
        job.job_type in services.GENERATE_JOB_TYPES.values()
        or job.job_type in services.CHAPTER_JOB_TYPES
    ):
        async_result = run_generation_job.delay(str(job.id))
    elif job.job_type == services.REBUILD_INDEX_JOB_TYPE:
        async_result = run_index_rebuild_job.delay(str(job.id))
    else:
        raise services.ConflictError("任务类型无效")
    services.set_task_celery_id(session, job.id, str(async_result.id))


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    data: TaskCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """创建后台任务。"""

    try:
        job = services.create_task(session, user_id, data)
        _enqueue_job(session, job)
        return _task_read(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("", response_model=list[TaskRead])
def list_tasks(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    project_id: Annotated[UUID | None, Query()] = None,
) -> list[TaskRead]:
    """列出当前用户可访问任务。"""

    try:
        return [
            _task_read(job) for job in services.list_tasks_for_user(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{job_id}", response_model=TaskRead)
def get_task(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """读取任务详情。"""

    try:
        return _task_read(services.get_task_for_user(session, user_id, job_id))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{job_id}/events")
def stream_task_events(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    settings: Annotated[Settings, Depends(provide_settings)],
    history_only: Annotated[bool, Query()] = False,
) -> StreamingResponse:
    """持续推送任务 SSE 事件。"""

    try:
        events = list(services.list_task_events_for_user(session, user_id, job_id))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc

    def generate() -> Iterator[str]:
        for event in events:
            yield f"data: {json.dumps(_event_payload(event), ensure_ascii=False)}\n\n"
        if history_only:
            return
        client = create_redis_client(settings)
        stream_key = task_event_stream_key(settings, job_id)
        last_id = "$"
        try:
            while True:
                messages: Any = client.xread({stream_key: last_id}, block=1000, count=10)
                for _, stream_events in messages:
                    for event_id, fields in stream_events:
                        last_id = str(event_id)
                        payload = fields.get("payload")
                        if payload is not None:
                            yield f"data: {payload}\n\n"
        finally:
            client.close()

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.post("/{job_id}/cancel", response_model=TaskActionResult)
def cancel_task(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    settings: Annotated[Settings, Depends(provide_settings)],
) -> TaskActionResult:
    """请求取消任务。"""

    try:
        job = services.mark_task_cancel_requested(session, user_id, job_id)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
    client = create_redis_client(settings)
    try:
        client.set(task_cancel_key(settings, job_id), "1", ex=3600)
    finally:
        client.close()
    return TaskActionResult(job_id=job.id, status=job.status, message="已设置取消标记")


@router.post("/{job_id}/retry", response_model=TaskRead)
def retry_task(
    job_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    settings: Annotated[Settings, Depends(provide_settings)],
) -> TaskRead:
    """重试失败或已取消任务。"""

    try:
        job = services.prepare_task_retry(session, user_id, job_id)
        client = create_redis_client(settings)
        try:
            client.delete(task_cancel_key(settings, job_id))
        finally:
            client.close()
        _enqueue_job(session, job)
        return _task_read(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
