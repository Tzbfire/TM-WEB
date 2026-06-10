"""AI Provider API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import (
    AiApiKeyCreate,
    AiApiKeyRead,
    AiKeyHealthRead,
    AiModelCreate,
    AiModelRead,
    AiProviderCreate,
    AiProviderRead,
    AiProviderUpdate,
    UsageRecordRead,
    UsageSummary,
)

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import services

router = APIRouter(prefix="/ai", tags=["ai"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/providers", response_model=list[AiProviderRead])
def list_providers(
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[AiProviderRead]:
    """列出 AI Provider。"""

    return [
        AiProviderRead.model_validate(provider)
        for provider in services.list_ai_providers(session)
    ]


@router.post("/providers", response_model=AiProviderRead, status_code=201)
def create_provider(
    data: AiProviderCreate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> AiProviderRead:
    """创建 AI Provider。"""

    try:
        return AiProviderRead.model_validate(services.create_ai_provider(session, data))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.patch("/providers/{provider_id}", response_model=AiProviderRead)
def update_provider(
    provider_id: UUID,
    data: AiProviderUpdate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> AiProviderRead:
    """更新 AI Provider。"""

    try:
        return AiProviderRead.model_validate(
            services.update_ai_provider(session, provider_id, data)
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/providers/{provider_id}/api-keys", response_model=AiApiKeyRead, status_code=201)
def create_provider_key(
    provider_id: UUID,
    data: AiApiKeyCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> AiApiKeyRead:
    """创建 Provider API key 元数据。"""

    try:
        return AiApiKeyRead.model_validate(
            services.create_ai_api_key(session, user_id, provider_id, data)
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/providers/{provider_id}/health-check", response_model=AiKeyHealthRead)
def health_check_provider(
    provider_id: UUID,
    session: Annotated[Session, Depends(provide_db_session)],
) -> AiKeyHealthRead:
    """执行 Provider health check。"""

    try:
        return AiKeyHealthRead.model_validate(
            services.run_provider_health_check(session, provider_id)
        )
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/models", response_model=list[AiModelRead])
def list_models(
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[AiModelRead]:
    """列出 AI 模型。"""

    return [AiModelRead.model_validate(model) for model in services.list_ai_models(session)]


@router.post("/models", response_model=AiModelRead, status_code=201)
def create_model(
    data: AiModelCreate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> AiModelRead:
    """创建 AI 模型。"""

    try:
        return AiModelRead.model_validate(services.create_ai_model(session, data))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/usage", response_model=UsageSummary)
def list_usage(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> UsageSummary:
    """读取当前用户 AI 用量。"""

    records = [
        UsageRecordRead.model_validate(record)
        for record in services.list_usage_records(session, user_id)
    ]
    return UsageSummary(
        total_prompt_tokens=sum(record.prompt_tokens for record in records),
        total_completion_tokens=sum(record.completion_tokens for record in records),
        total_tokens=sum(record.total_tokens for record in records),
        total_duration_ms=sum(record.duration_ms for record in records),
        records=records,
    )
