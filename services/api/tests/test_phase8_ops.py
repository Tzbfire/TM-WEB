"""Phase 8 上线安全运维测试。"""

import pytest
from fastapi import FastAPI
from test_phase1_projects import build_client
from tm_api.deps import provide_settings
from tm_api.routes import health as health_routes
from tm_shared.config import Settings
from tm_shared.health import HealthResult
from tm_shared.security import check_production_config


def test_development_config_does_not_report_production_risks() -> None:
    """开发环境默认配置不作为生产阻断风险。"""

    settings = Settings()

    assert check_production_config(settings) == []


def test_production_config_reports_default_secret_without_leaking_value() -> None:
    """生产环境默认密钥会报风险，但不泄露原始配置值。"""

    settings = Settings(
        TM_ENV="production",
        TM_REQUIRE_PRODUCTION_SECRETS=True,
        DATABASE_URL="postgresql+psycopg://tm_web:tm_web_dev_password@localhost:5432/tm_web",
        S3_SECRET_ACCESS_KEY="tmwebminiosecret",
        S3_ACCESS_KEY_ID="tmwebminio",
        TM_PUBLIC_BASE_URL="http://localhost:3000",
        TM_ALLOWED_HOSTS="*",
    )

    risks = check_production_config(settings)
    text = str([risk.to_dict() for risk in risks])

    assert risks
    assert "tm_web_dev_password" not in text
    assert "tmwebminiosecret" not in text


def test_health_config_endpoint_returns_sanitized_risks() -> None:
    """配置安全检查接口只返回结构化风险，不返回敏感值。"""

    client = build_client()
    settings = Settings(
        TM_ENV="production",
        TM_REQUIRE_PRODUCTION_SECRETS=True,
        DATABASE_URL="postgresql+psycopg://tm_web:tm_web_dev_password@localhost:5432/tm_web",
        S3_SECRET_ACCESS_KEY="tmwebminiosecret",
        TM_PUBLIC_BASE_URL="http://localhost:3000",
        TM_ALLOWED_HOSTS="*",
    )

    def override_settings() -> Settings:
        return settings

    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[provide_settings] = override_settings

    response = client.get("/api/health/config")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "error"
    assert data["risk_count"] > 0
    assert "tm_web_dev_password" not in response.text
    assert "tmwebminiosecret" not in response.text


def test_ready_endpoint_aggregates_health_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    """综合就绪接口聚合数据库、Redis、对象存储和配置检查。"""

    client = build_client()
    settings = Settings(TM_ENV="development")

    def override_settings() -> Settings:
        return settings

    def fake_ready_payload(_settings: Settings) -> dict[str, object]:
        return {
            "status": "ok",
            "checks": {
                "database": HealthResult(status="ok", detail="db ok").to_dict(),
                "redis": HealthResult(status="ok", detail="redis ok").to_dict(),
                "storage": HealthResult(status="ok", detail="storage ok").to_dict(),
                "config": HealthResult(status="ok", detail="configuration security ok").to_dict(),
            },
        }

    monkeypatch.setattr(health_routes, "ready_payload", fake_ready_payload)
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[provide_settings] = override_settings

    response = client.get("/api/health/ready")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert set(data["checks"]) == {"database", "redis", "storage", "config"}
    assert data["checks"]["database"]["detail"] == "db ok"
