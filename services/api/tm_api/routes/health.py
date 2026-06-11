"""健康检查路由。"""

from typing import Annotated

from fastapi import APIRouter, Depends
from tm_shared.config import Settings
from tm_shared.health import HealthResult, check_database, check_redis, check_storage, ready_payload
from tm_shared.security import config_security_payload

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


@router.get("/health/config")
def health_config(settings: Annotated[Settings, Depends(provide_settings)]) -> dict[str, object]:
    """生产配置安全检查。"""

    return config_security_payload(settings)


@router.get("/health/ready")
def health_ready(settings: Annotated[Settings, Depends(provide_settings)]) -> dict[str, object]:
    """综合上线就绪健康检查。"""

    return ready_payload(settings)
