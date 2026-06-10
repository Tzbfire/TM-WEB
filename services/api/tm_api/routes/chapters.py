"""章节 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import (
    ChapterDetailRead,
    ChapterGenerateCreate,
    ChapterRead,
    ChapterRewriteCreate,
    ChapterVersionRead,
    TaskRead,
)

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_api.routes.tasks import _enqueue_job
from tm_domain import services

router = APIRouter(prefix="/projects/{project_id}/chapters", tags=["chapters"])


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/{chapter_id}/generate", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_chapter_generate_task(
    project_id: UUID,
    chapter_id: UUID,
    data: ChapterGenerateCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """创建章节正文生成任务。"""

    try:
        job = services.create_chapter_generate_task(
            session, user_id, project_id, chapter_id, data
        )
        _enqueue_job(session, job)
        return TaskRead.model_validate(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/{chapter_id}/rewrite", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_chapter_rewrite_task(
    project_id: UUID,
    chapter_id: UUID,
    data: ChapterRewriteCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """创建章节 AutoRewrite 任务。"""

    try:
        job = services.create_chapter_rewrite_task(
            session, user_id, project_id, chapter_id, data
        )
        _enqueue_job(session, job)
        return TaskRead.model_validate(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/{chapter_id}/versions/{version_id}/restore",
    response_model=ChapterDetailRead,
)
def restore_chapter_version(
    project_id: UUID,
    chapter_id: UUID,
    version_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ChapterDetailRead:
    """恢复章节到历史版本 metadata。"""

    try:
        chapter = services.restore_chapter_version(
            session, user_id, project_id, chapter_id, version_id
        )
        detail = ChapterDetailRead.model_validate(chapter)
        detail.versions = [
            ChapterVersionRead.model_validate(version)
            for version in services.list_chapter_versions(
                session, user_id, project_id, chapter_id
            )
        ]
        return detail
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("", response_model=list[ChapterRead])
def list_chapters(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[ChapterRead]:
    """列出章节 metadata。"""

    try:
        return [
            ChapterRead.model_validate(chapter)
            for chapter in services.list_chapters(session, user_id, project_id)
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{chapter_id}", response_model=ChapterDetailRead)
def get_chapter(
    project_id: UUID,
    chapter_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ChapterDetailRead:
    """读取章节详情与版本 metadata。"""

    try:
        chapter = services.get_chapter(session, user_id, project_id, chapter_id)
        detail = ChapterDetailRead.model_validate(chapter)
        detail.versions = [
            ChapterVersionRead.model_validate(version)
            for version in services.list_chapter_versions(session, user_id, project_id, chapter_id)
        ]
        return detail
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/{chapter_id}/versions", response_model=list[ChapterVersionRead])
def list_chapter_versions(
    project_id: UUID,
    chapter_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[ChapterVersionRead]:
    """列出章节版本 metadata。"""

    try:
        return [
            ChapterVersionRead.model_validate(version)
            for version in services.list_chapter_versions(
                session, user_id, project_id, chapter_id
            )
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
