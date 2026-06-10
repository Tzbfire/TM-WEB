"""API 依赖。"""

from collections.abc import Generator
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from tm_domain.database import create_session_factory
from tm_domain.services import NotFoundError, get_user
from tm_shared.config import Settings, get_settings

from tm_domain import models


def provide_settings() -> Generator[Settings, None, None]:
    """为 FastAPI endpoint 提供配置对象。"""

    yield get_settings()


def provide_db_session() -> Generator[Session, None, None]:
    """为 FastAPI endpoint 提供数据库会话。"""

    session = create_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def provide_current_user_id(x_tm_user_id: Annotated[UUID | None, Header()] = None) -> UUID:
    """读取开发/测试阶段的当前用户 ID。"""

    if x_tm_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少 X-TM-User-Id 请求头",
        )
    return x_tm_user_id


def provide_current_user(
    user_id: Annotated[UUID, Depends(provide_current_user_id)],
    session: Annotated[Session, Depends(provide_db_session)],
) -> models.User:
    """读取当前用户。"""

    try:
        return get_user(session, user_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
