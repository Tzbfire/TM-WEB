"""生产安全配置检查。"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from tm_shared.config import Settings


@dataclass(frozen=True)
class ConfigRisk:
    """单项配置风险。"""

    code: str
    field: str
    severity: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        """转换为 API 安全响应。"""

        return {
            "code": self.code,
            "field": self.field,
            "severity": self.severity,
            "detail": self.detail,
        }


_DEV_SECRET_MARKERS = (
    "tm_web_dev_password",
    "tm_web_test_password",
    "tmwebminiosecret",
    "tmwebtestsecret",
    "changeme",
    "change_me",
    "please-change",
    "example-secret",
    "placeholder",
)

_PLACEHOLDER_MARKERS = (
    "example.com",
    "your-domain",
    "your-",
    "<",
    ">",
)

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "host.docker.internal"}


PRODUCTION_ENVS = {"prod", "production"}


def is_production_like(settings: Settings) -> bool:
    """判断当前配置是否应执行生产级安全检查。"""

    return settings.tm_env.lower() in PRODUCTION_ENVS or settings.require_production_secrets


def _contains_marker(value: str, markers: tuple[str, ...]) -> bool:
    normalized = value.lower()
    return any(marker in normalized for marker in markers)


def _url_host(value: str) -> str:
    parsed = urlparse(value)
    return parsed.hostname or ""


def _secret_risk(field: str, value: str) -> ConfigRisk | None:
    if not value.strip():
        return ConfigRisk(
            code="empty_secret",
            field=field,
            severity="high",
            detail="生产环境敏感配置不能为空。",
        )
    if _contains_marker(value, _DEV_SECRET_MARKERS):
        return ConfigRisk(
            code="default_secret",
            field=field,
            severity="high",
            detail="生产环境敏感配置疑似仍为开发默认值或占位符。",
        )
    return None


def _url_risk(field: str, value: str, allow_local: bool = False) -> ConfigRisk | None:
    host = _url_host(value)
    if not host:
        return ConfigRisk(
            code="invalid_url",
            field=field,
            severity="high",
            detail="生产环境 URL 配置格式无效。",
        )
    if not allow_local and host in _LOCAL_HOSTS:
        return ConfigRisk(
            code="local_url",
            field=field,
            severity="medium",
            detail="生产环境 URL 不应指向 localhost 或开发机地址。",
        )
    if _contains_marker(value, _PLACEHOLDER_MARKERS):
        return ConfigRisk(
            code="placeholder_url",
            field=field,
            severity="medium",
            detail="生产环境 URL 疑似仍为示例域名或占位符。",
        )
    return None


def _plain_value_risk(field: str, value: str) -> ConfigRisk | None:
    if not value.strip():
        return ConfigRisk(
            code="empty_value",
            field=field,
            severity="medium",
            detail="生产环境必要配置不能为空。",
        )
    if _contains_marker(value, _PLACEHOLDER_MARKERS):
        return ConfigRisk(
            code="placeholder_value",
            field=field,
            severity="medium",
            detail="生产环境配置疑似仍为示例值或占位符。",
        )
    return None


def check_production_config(settings: Settings) -> list[ConfigRisk]:
    """检查生产配置风险，不返回任何配置原始值。"""

    if not is_production_like(settings):
        return []

    risks: list[ConfigRisk] = []
    for field, value in (
        ("DATABASE_URL", settings.database_url),
        ("S3_SECRET_ACCESS_KEY", settings.s3_secret_access_key),
        ("S3_ACCESS_KEY_ID", settings.s3_access_key_id),
    ):
        risk = _secret_risk(field, value)
        if risk is not None:
            risks.append(risk)

    for field, value in (
        ("DATABASE_URL", settings.database_url),
        ("REDIS_URL", settings.redis_url),
        ("CELERY_BROKER_URL", settings.celery_broker_url),
        ("CELERY_RESULT_BACKEND", settings.celery_result_backend),
        ("S3_ENDPOINT_URL", settings.s3_endpoint_url),
        ("TM_PUBLIC_BASE_URL", settings.public_base_url),
    ):
        risk = _url_risk(field, value, allow_local=field.startswith("CELERY_"))
        if risk is not None:
            risks.append(risk)

    for field, value in (
        ("TM_ALLOWED_HOSTS", settings.tm_allowed_hosts),
        ("TM_API_CORS_ORIGINS", settings.tm_api_cors_origins),
        ("TM_BACKUP_DIR", settings.backup_dir),
        ("S3_BUCKET", settings.s3_bucket),
    ):
        risk = _plain_value_risk(field, value)
        if risk is not None:
            risks.append(risk)

    if "*" in settings.allowed_hosts:
        risks.append(
            ConfigRisk(
                code="wildcard_host",
                field="TM_ALLOWED_HOSTS",
                severity="medium",
                detail="生产环境不应使用通配 allowed hosts。",
            )
        )
    if any(origin == "*" for origin in settings.cors_origins):
        risks.append(
            ConfigRisk(
                code="wildcard_cors",
                field="TM_API_CORS_ORIGINS",
                severity="high",
                detail="生产环境不应允许任意 CORS origin。",
            )
        )
    if settings.backup_retention_days < 1:
        risks.append(
            ConfigRisk(
                code="invalid_backup_retention",
                field="TM_BACKUP_RETENTION_DAYS",
                severity="medium",
                detail="生产环境备份保留天数必须大于 0。",
            )
        )
    return risks


def config_security_payload(settings: Settings) -> dict[str, Any]:
    """生成不含敏感值的配置安全检查响应。"""

    risks = check_production_config(settings)
    return {
        "status": "ok" if not risks else "error",
        "environment": settings.tm_env,
        "requires_production_secrets": settings.require_production_secrets,
        "risk_count": len(risks),
        "risks": [risk.to_dict() for risk in risks],
    }
