"""项目 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import ProjectCreate, ProjectRead

from tm_api.deps import provide_current_user_id, provide_db_session
from tm_domain import services

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    data: ProjectCreate,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ProjectRead:
    """创建项目。"""

    try:
        return ProjectRead.model_validate(services.create_project(session, user_id, data))
    except services.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("", response_model=list[ProjectRead])
def list_projects(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> list[ProjectRead]:
    """列出当前用户可访问项目。"""

    try:
        return [
            ProjectRead.model_validate(project)
            for project in services.list_projects_for_user(session, user_id)
        ]
    except services.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: UUID,
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> ProjectRead:
    """读取当前用户可访问项目。"""

    try:
        return ProjectRead.model_validate(
            services.get_project_for_user(session, user_id, project_id)
        )
    except services.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
