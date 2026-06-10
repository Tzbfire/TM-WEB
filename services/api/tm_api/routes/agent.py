"""Agent 运行时 API。"""

import json
from collections.abc import Iterator
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from tm_domain.schemas import (
    AgentEventRead,
    AgentMessageCreate,
    AgentMessageRead,
    AgentRunCreate,
    AgentRunRead,
    AgentRunSummary,
    TaskActionResult,
    ToolCallRead,
    ToolDecisionRequest,
    ToolResultRead,
)
from tm_shared.config import Settings
from tm_shared.redis import agent_cancel_key, agent_event_stream_key, create_redis_client
from tm_worker.tasks import run_agent_runtime_job

from tm_api.deps import provide_current_user_id, provide_db_session, provide_settings
from tm_domain import models, services

router = APIRouter(prefix="/agent", tags=["agent"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def _event_payload(event: models.AgentEvent) -> dict[str, Any]:
    """转换 Agent 事件为前端事件协议。"""

    return {
        "id": str(event.id),
        "run_id": str(event.run_id),
        "type": event.event_type,
        "event_type": event.event_type,
        "phase": event.phase,
        "percent": event.percent,
        "message": event.message,
        "payload": event.payload_json,
        "payload_json": event.payload_json,
        "created_at": event.created_at.isoformat(),
    }


def _tool_result_read(result: models.ToolResult) -> ToolResultRead:
    """转换 Tool result 响应。"""

    return ToolResultRead.model_validate(result)


def _tool_call_read(session: Session, tool_call: models.ToolCall) -> ToolCallRead:
    """转换 Tool call 响应并补齐 results。"""

    data = ToolCallRead.model_validate(tool_call)
    data.results = [
        _tool_result_read(result) for result in services.list_tool_results(session, tool_call.id)
    ]
    return data


def _agent_message_read(message: models.AgentMessage) -> AgentMessageRead:
    """转换 Agent message 响应。"""

    return AgentMessageRead.model_validate(message)


def _agent_run_summary(run: models.AgentRun) -> AgentRunSummary:
    """转换 Agent run 摘要响应。"""

    return AgentRunSummary.model_validate(run)


def _agent_run_read(session: Session, user_id: UUID, run: models.AgentRun) -> AgentRunRead:
    """转换 Agent run 详情响应。"""

    data = AgentRunRead.model_validate(run)
    data.messages = [
        _agent_message_read(message)
        for message in services.list_agent_messages_for_user(session, user_id, run.id)
    ]
    data.events = [
        AgentEventRead(**_event_payload(agent_event))
        for agent_event in services.list_agent_events_for_user(session, user_id, run.id)
    ]
    data.tool_calls = [
        _tool_call_read(session, tool_call)
        for tool_call in services.list_tool_calls_for_run(session, user_id, run.id)
    ]
    return data


def _enqueue_agent_run(run: models.AgentRun) -> None:
    """提交 Agent runtime Celery 任务。"""

    run_agent_runtime_job.delay(str(run.id))


@router.post("/runs", response_model=AgentRunRead, status_code=status.HTTP_201_CREATED)
def create_agent_run(
    data: AgentRunCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AgentRunRead:
    """创建 Agent run。"""

    try:
        run = services.create_agent_run(session, user_id, data)
        _enqueue_agent_run(run)
        return _agent_run_read(session, user_id, run)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/runs", response_model=list[AgentRunSummary])
def list_agent_runs(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    project_id: Annotated[UUID | None, Query()] = None,
) -> list[AgentRunSummary]:
    """列出当前用户可访问 Agent run。"""

    try:
        return [
            _agent_run_summary(run)
            for run in services.list_agent_runs(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/runs/{run_id}", response_model=AgentRunRead)
def get_agent_run(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AgentRunRead:
    """读取 Agent run 详情。"""

    try:
        run = services.get_agent_run_for_user(session, user_id, run_id)
        return _agent_run_read(session, user_id, run)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/runs/{run_id}/events")
def stream_agent_events(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    settings: Annotated[Settings, Depends(provide_settings)],
    history_only: Annotated[bool, Query()] = False,
) -> StreamingResponse:
    """持续推送 Agent SSE 事件。"""

    try:
        events = list(services.list_agent_events_for_user(session, user_id, run_id))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc

    def generate() -> Iterator[str]:
        for event in events:
            yield f"data: {json.dumps(_event_payload(event), ensure_ascii=False)}\n\n"
        if history_only:
            return
        client = create_redis_client(settings)
        stream_key = agent_event_stream_key(settings, run_id)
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


@router.post("/runs/{run_id}/cancel", response_model=TaskActionResult)
def cancel_agent_run(
    run_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
    settings: Annotated[Settings, Depends(provide_settings)],
) -> TaskActionResult:
    """请求取消 Agent run。"""

    try:
        run = services.cancel_agent_run(session, user_id, run_id)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
    client = create_redis_client(settings)
    try:
        client.set(agent_cancel_key(settings, run_id), "1", ex=3600)
    finally:
        client.close()
    return TaskActionResult(job_id=run.id, status=run.status, message="已设置取消标记")


@router.post("/runs/{run_id}/messages", response_model=AgentRunRead)
def append_agent_message(
    run_id: UUID,
    data: AgentMessageCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AgentRunRead:
    """追加 Agent 消息。"""

    try:
        services.append_agent_message(session, user_id, run_id, data)
        run = services.get_agent_run_for_user(session, user_id, run_id)
        if run.status not in services.AGENT_TERMINAL_STATUSES and run.status != "waiting_confirm":
            _enqueue_agent_run(run)
        return _agent_run_read(session, user_id, run)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/runs/{run_id}/tool-calls/{tool_call_id}/confirm", response_model=AgentRunRead)
def confirm_tool_call(
    run_id: UUID,
    tool_call_id: UUID,
    data: ToolDecisionRequest,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AgentRunRead:
    """确认并应用 Tool call。"""

    try:
        services.apply_agent_tool_call(session, user_id, run_id, tool_call_id, data)
        run = services.get_agent_run_for_user(session, user_id, run_id)
        return _agent_run_read(session, user_id, run)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/runs/{run_id}/tool-calls/{tool_call_id}/reject", response_model=AgentRunRead)
def reject_tool_call(
    run_id: UUID,
    tool_call_id: UUID,
    data: ToolDecisionRequest,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AgentRunRead:
    """拒绝 Tool call。"""

    try:
        services.reject_tool_call(session, user_id, run_id, tool_call_id, data)
        run = services.get_agent_run_for_user(session, user_id, run_id)
        return _agent_run_read(session, user_id, run)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
