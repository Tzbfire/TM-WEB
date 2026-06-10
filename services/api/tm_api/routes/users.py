"""用户 API。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.schemas import UserCreate, UserRead

from tm_api.deps import provide_db_session
from tm_domain import services

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    data: UserCreate,
    session: Annotated[Session, Depends(provide_db_session)],
) -> UserRead:
    """创建用户。"""

    try:
        return UserRead.model_validate(services.create_user(session, data))
    except services.ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/{user_id}", response_model=UserRead)
def get_user(
    user_id: UUID,
    session: Annotated[Session, Depends(provide_db_session)],
) -> UserRead:
    """读取用户。"""

    try:
        return UserRead.model_validate(services.get_user(session, user_id))
    except services.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
