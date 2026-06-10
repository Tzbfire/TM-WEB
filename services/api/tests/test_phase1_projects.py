"""Phase 1 用户与项目测试。"""

from collections.abc import Generator
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from tm_api.deps import provide_db_session
from tm_api.main import create_app
from tm_domain.database import Base


def build_client() -> TestClient:
    """创建使用内存数据库的测试客户端。"""

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    app = create_app()
    app.state.session_factory = session_factory

    def override_session() -> Generator[Session, None, None]:
        session = session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[provide_db_session] = override_session
    return TestClient(app)


def create_user(client: TestClient, email: str) -> dict[str, Any]:
    """创建测试用户。"""

    response = client.post("/api/users", json={"email": email, "display_name": email})
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data, dict)
    return data


def test_user_can_create_and_list_own_project() -> None:
    client = build_client()
    user = create_user(client, "owner@example.com")

    response = client.post(
        "/api/projects",
        headers={"X-TM-User-Id": user["id"]},
        json={"name": "测试项目", "description": "项目描述"},
    )

    assert response.status_code == 201
    project = response.json()
    assert project["name"] == "测试项目"
    assert project["owner_id"] == user["id"]

    list_response = client.get("/api/projects", headers={"X-TM-User-Id": user["id"]})
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [project["id"]]


def test_user_cannot_read_other_users_project() -> None:
    client = build_client()
    owner = create_user(client, "owner@example.com")
    other = create_user(client, "other@example.com")
    project_response = client.post(
        "/api/projects",
        headers={"X-TM-User-Id": owner["id"]},
        json={"name": "隔离项目"},
    )
    assert project_response.status_code == 201

    forbidden_response = client.get(
        f"/api/projects/{project_response.json()['id']}",
        headers={"X-TM-User-Id": other["id"]},
    )

    assert forbidden_response.status_code == 404
