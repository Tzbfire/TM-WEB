"""API 基础健康检查测试。"""

from fastapi.testclient import TestClient
from tm_api.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api"}
