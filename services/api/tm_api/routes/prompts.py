"""Prompt API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from tm_domain.schemas import (
    PromptSyncResult,
    PromptTemplateDetail,
    PromptTemplateSummary,
    PromptTemplateUpdate,
    PromptTestResultRead,
    PromptTestRunCreate,
    PromptTestRunRead,
    PromptVersionCreate,
    PromptVersionRead,
)
from tm_prompts.sync import sync_builtin_prompts

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import models, services

router = APIRouter(prefix="/prompts", tags=["prompts"])
prompt_tests_router = APIRouter(prefix="/prompt-tests", tags=["prompt-tests"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def _version_read(version: models.PromptVersion) -> PromptVersionRead:
    """转换 Prompt 版本响应。"""

    return PromptVersionRead.model_validate(version)


def _summary_read(
    template: models.PromptTemplate,
    category: models.PromptCategory,
    version: models.PromptVersion | None,
) -> PromptTemplateSummary:
    """转换 Prompt 摘要响应。"""

    return PromptTemplateSummary(
        id=template.id,
        slug=template.slug,
        name=template.name,
        description=template.description,
        category=category.name,
        category_slug=category.slug,
        is_builtin=template.is_builtin,
        current_version=version.version if version else None,
        created_at=template.created_at,
        updated_at=template.updated_at,
    )


def _detail_read(
    template: models.PromptTemplate,
    category: models.PromptCategory,
    versions: list[models.PromptVersion],
) -> PromptTemplateDetail:
    """转换 Prompt 详情响应。"""

    current = versions[0] if versions else None
    return PromptTemplateDetail(
        **_summary_read(template, category, current).model_dump(),
        current_version_content=current.content if current else None,
        current_version_payload=current.payload_json if current else None,
        versions=[_version_read(version) for version in versions],
    )


def _test_run_read(
    run: models.PromptTestRun,
    result: models.PromptTestResult | None,
) -> PromptTestRunRead:
    """转换 Prompt 测试响应。"""

    return PromptTestRunRead(
        id=run.id,
        template_id=run.template_id,
        version_id=run.version_id,
        user_id=run.user_id,
        project_id=run.project_id,
        provider_id=run.provider_id,
        model_id=run.model_id,
        status=run.status,
        duration_ms=run.duration_ms,
        input_json=run.input_json,
        error_message=run.error_message,
        payload_json=run.payload_json,
        created_at=run.created_at,
        updated_at=run.updated_at,
        result=PromptTestResultRead.model_validate(result) if result else None,
    )


@router.post("/sync-builtins", response_model=PromptSyncResult)
def sync_builtins(
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptSyncResult:
    """同步内置 Prompt 模板。"""

    return sync_builtin_prompts(session)


@router.get("", response_model=list[PromptTemplateSummary])
def list_prompts(
    session: Annotated[Session, Depends(provide_db_session)],
    category: Annotated[str | None, Query()] = None,
    builtin: Annotated[bool | None, Query()] = None,
) -> list[PromptTemplateSummary]:
    """列出 Prompt 模板。"""

    return [
        _summary_read(template, prompt_category, version)
        for template, prompt_category, version in services.list_prompt_templates(
            session, category_slug=category, builtin=builtin
        )
    ]


@router.get("/{template_id}", response_model=PromptTemplateDetail)
def get_prompt(
    template_id: UUID,
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptTemplateDetail:
    """读取 Prompt 模板详情。"""

    try:
        template, category, versions = services.get_prompt_template_detail(session, template_id)
        return _detail_read(template, category, versions)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.patch("/{template_id}", response_model=PromptTemplateDetail)
def update_prompt(
    template_id: UUID,
    data: PromptTemplateUpdate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptTemplateDetail:
    """更新 Prompt 模板元数据。"""

    try:
        services.update_prompt_template(session, template_id, data)
        template, category, versions = services.get_prompt_template_detail(session, template_id)
        return _detail_read(template, category, versions)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/{template_id}/versions", response_model=PromptVersionRead, status_code=201)
def create_version(
    template_id: UUID,
    data: PromptVersionCreate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptVersionRead:
    """创建 Prompt 新版本。"""

    try:
        return _version_read(services.create_prompt_version(session, template_id, data))
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/{template_id}/test-runs", response_model=PromptTestRunRead, status_code=201)
def create_test_run(
    template_id: UUID,
    data: PromptTestRunCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptTestRunRead:
    """运行一次 Prompt 测试。"""

    try:
        run, result = services.run_prompt_test(session, user_id, template_id, data)
        return _test_run_read(run, result)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@prompt_tests_router.get("", response_model=list[PromptTestRunRead])
def list_prompt_tests(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[PromptTestRunRead]:
    """列出 Prompt 测试运行。"""

    return [
        _test_run_read(run, result)
        for run, result in services.list_prompt_test_runs(session, user_id)
    ]
