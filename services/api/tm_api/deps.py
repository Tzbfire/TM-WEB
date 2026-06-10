"""API 依赖。"""

from collections.abc import Generator

from tm_shared.config import Settings, get_settings


def provide_settings() -> Generator[Settings, None, None]:
    """为 FastAPI endpoint 提供配置对象。"""

    yield get_settings()
