"""健康检查路由。"""

from typing import Annotated

from fastapi import APIRouter, Depends
from tm_shared.config import Settings
from tm_shared.health import HealthResult, check_database, check_redis, check_storage

from tm_api.deps import provide_settings

router = APIRouter(tags=["health"])


def _status_payload(result: HealthResult) -> dict[str, str]:
    return result.to_dict()


@router.get("/health")
def health() -> dict[str, str]:
    """API 进程基础健康检查。"""

    return {"status": "ok", "service": "api"}


@router.get("/health/db")
def health_db(settings: Annotated[Settings, Depends(provide_settings)]) -> dict[str, str]:
    """PostgreSQL 健康检查。"""

    return _status_payload(check_database(settings))


@router.get("/health/redis")
def health_redis(settings: Annotated[Settings, Depends(provide_settings)]) -> dict[str, str]:
    """Redis 健康检查。"""

    return _status_payload(check_redis(settings))


@router.get("/health/storage")
def health_storage(settings: Annotated[Settings, Depends(provide_settings)]) -> dict[str, str]:
    """对象存储健康检查。"""

    return _status_payload(check_storage(settings))
