"""SQLAlchemy 数据库基础设施。"""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from tm_shared.config import Settings, get_settings


class Base(DeclarativeBase):
    """领域模型声明式基类。"""


def create_db_engine(settings: Settings | None = None) -> Engine:
    """根据配置创建数据库 engine。"""

    resolved_settings = settings or get_settings()
    connect_args: dict[str, object] = {}
    if resolved_settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(
        resolved_settings.database_url, pool_pre_ping=True, connect_args=connect_args
    )


def create_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """创建 session factory。"""

    return sessionmaker(bind=create_db_engine(settings), autoflush=False, autocommit=False)


def session_scope(settings: Settings | None = None) -> Generator[Session, None, None]:
    """提供带提交/回滚语义的 session。"""

    session = create_session_factory(settings)()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
