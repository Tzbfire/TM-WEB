"""生成工作台 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import (
    BlueprintRead,
    ChapterPlanRead,
    GenerateArtifactRead,
    GenerateTaskCreate,
    TaskRead,
    VolumeDesignRead,
)
from tm_worker.tasks import run_generation_job

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import models, services

router = APIRouter(prefix="/projects/{project_id}/generate", tags=["generate"])

ArtifactRead = GenerateArtifactRead | VolumeDesignRead | ChapterPlanRead | BlueprintRead

ARTIFACT_READ_MODELS: dict[str, type[GenerateArtifactRead]] = {
    "outlines": GenerateArtifactRead,
    "volumes": VolumeDesignRead,
    "chapter-plans": ChapterPlanRead,
    "blueprints": BlueprintRead,
}


def _handle_domain_error(exc: services.DomainError) -> HTTPException:
    """把领域错误转为 HTTP 错误。"""

    if isinstance(exc, services.ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, services.PermissionDeniedError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


def _artifact_read(artifact_type: str, artifact: models.GeneratedContentMixin) -> ArtifactRead:
    """转换生成结果响应。"""

    schema = ARTIFACT_READ_MODELS.get(artifact_type)
    if schema is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="生成结果类型不存在")
    return schema.model_validate(artifact)


def _enqueue_job(session: Session, job: models.GenerationJob) -> None:
    """提交生成 Celery 任务。"""

    async_result = run_generation_job.delay(str(job.id))
    services.set_task_celery_id(session, job.id, str(async_result.id))


@router.get(
    "/{artifact_type}",
    response_model=list[GenerateArtifactRead | VolumeDesignRead | ChapterPlanRead | BlueprintRead],
)
def list_generate_artifacts(
    project_id: UUID,
    artifact_type: str,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[ArtifactRead]:
    """列出生成结果 metadata。"""

    try:
        return [
            _artifact_read(artifact_type, artifact)
            for artifact in services.list_generate_artifacts(
                session, user_id, project_id, artifact_type
            )
        ]
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.post("/{artifact_type}/tasks", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_generate_task(
    project_id: UUID,
    artifact_type: str,
    data: GenerateTaskCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> TaskRead:
    """创建生成后台任务。"""

    try:
        job = services.create_generate_task(session, user_id, project_id, artifact_type, data)
        _enqueue_job(session, job)
        return TaskRead.model_validate(job)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc


@router.get(
    "/{artifact_type}/{artifact_id}",
    response_model=GenerateArtifactRead | VolumeDesignRead | ChapterPlanRead | BlueprintRead,
)
def get_generate_artifact(
    project_id: UUID,
    artifact_type: str,
    artifact_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ArtifactRead:
    """读取生成结果 metadata。"""

    try:
        artifact = services.get_generate_artifact(
            session, user_id, project_id, artifact_type, artifact_id
        )
        return _artifact_read(artifact_type, artifact)
    except services.DomainError as exc:
        raise _handle_domain_error(exc) from exc
