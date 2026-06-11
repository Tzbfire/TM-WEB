"""基础设施健康检查工具。"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import boto3
from botocore.client import Config
from redis import Redis
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from tm_shared.config import Settings
from tm_shared.security import check_production_config


@dataclass(frozen=True)
class HealthResult:
    """单项健康检查结果。"""

    status: str
    detail: str

    @property
    def ok(self) -> bool:
        """检查是否成功。"""

        return self.status == "ok"

    def to_dict(self) -> dict[str, str]:
        """转换为 API 响应字典。"""

        return {"status": self.status, "detail": self.detail}


def _safe_check(check: Callable[[], str]) -> HealthResult:
    try:
        detail = check()
    except Exception as exc:  # noqa: BLE001 - health endpoint 需要吞掉具体异常并返回失败状态
        return HealthResult(status="error", detail=str(exc))
    return HealthResult(status="ok", detail=detail)


def check_database(settings: Settings) -> HealthResult:
    """检查 PostgreSQL 是否可用。"""

    def run() -> str:
        engine: Engine = create_engine(settings.database_url, pool_pre_ping=True)
        try:
            with engine.connect() as connection:
                connection.execute(text("select 1"))
        finally:
            engine.dispose()
        return "database connection ok"

    return _safe_check(run)


def check_redis(settings: Settings) -> HealthResult:
    """检查 Redis 是否可用。"""

    def run() -> str:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        try:
            client.ping()
        finally:
            client.close()
        return "redis ping ok"

    return _safe_check(run)


def check_storage(settings: Settings) -> HealthResult:
    """检查 S3-compatible 对象存储是否可用。"""

    def run() -> str:
        client: Any = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
            config=Config(signature_version="s3v4"),
        )
        client.head_bucket(Bucket=settings.s3_bucket)
        return "storage bucket ok"

    return _safe_check(run)


def check_config_security(settings: Settings) -> HealthResult:
    """检查生产配置是否存在高风险项。"""

    risks = check_production_config(settings)
    if risks:
        return HealthResult(status="error", detail=f"production config has {len(risks)} risk(s)")
    return HealthResult(status="ok", detail="configuration security ok")


def ready_checks(settings: Settings) -> dict[str, HealthResult]:
    """执行上线就绪所需的综合健康检查。"""

    return {
        "database": check_database(settings),
        "redis": check_redis(settings),
        "storage": check_storage(settings),
        "config": check_config_security(settings),
    }


def ready_payload(settings: Settings) -> dict[str, Any]:
    """生成综合健康检查响应。"""

    checks = ready_checks(settings)
    status = "ok" if all(result.ok for result in checks.values()) else "error"
    return {
        "status": status,
        "checks": {name: result.to_dict() for name, result in checks.items()},
    }
