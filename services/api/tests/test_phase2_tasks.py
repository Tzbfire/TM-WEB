"""Phase 2 任务系统测试。"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_phase1_projects import build_client, create_user
from tm_domain.schemas import TaskCreate, TaskEventCreate
from tm_shared.config import Settings
from tm_shared.redis import task_cancel_key, task_event_stream_key

from tm_domain import services

TASK_DELAY_PATH = "tm_api.routes.tasks.run_demo_generation_job.delay"


class FakeAsyncResult:
    """测试 Celery async result。"""

    id = "celery-test-id"


class FakeRedis:
    """测试 Redis client。"""

    values: dict[str, str] = {}
    deleted: list[str] = []

    @classmethod
    def reset(cls) -> None:
        """重置测试状态。"""

        cls.values = {}
        cls.deleted = []

    @classmethod
    def from_url(cls, *_args: object, **_kwargs: object) -> "FakeRedis":
        """兼容 Redis.from_url。"""

        return cls()

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        """记录写入的 key。"""

        self.values[key] = value

    def delete(self, key: str) -> None:
        """记录删除的 key。"""

        self.deleted.append(key)
        self.values.pop(key, None)

    def xread(self, *_args: object, **_kwargs: object) -> list[object]:
        """测试 SSE 增量读取。"""

        return []

    def close(self) -> None:
        """关闭测试 client。"""


def build_project(client: TestClient) -> tuple[dict[str, Any], dict[str, Any]]:
    """创建测试用户与项目。"""

    user = create_user(client, "phase2@example.com")
    response = client.post(
        "/api/projects",
        headers={"X-TM-User-Id": user["id"]},
        json={"name": "Phase 2 项目"},
    )
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data, dict)
    return user, data


def mark_task_failed(client: TestClient, job_id: str) -> None:
    """直接标记测试任务失败。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        services.update_task_progress(
            session,
            UUID(job_id),
            status="failed",
            phase="failed",
            percent=30,
            error_message="测试失败",
        )
        session.commit()
    finally:
        session.close()


def create_event_task(client: TestClient, user_id: str, project_id: str) -> str:
    """直接创建带历史事件的测试任务。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.create_task(
            session,
            UUID(user_id),
            TaskCreate(project_id=UUID(project_id), title="事件任务"),
        )
        services.append_task_event(
            session,
            job.id,
            TaskEventCreate(
                event_type="progress",
                phase="thinking",
                percent=20,
                message="历史事件",
            ),
        )
        session.commit()
        return str(job.id)
    finally:
        session.close()


def test_create_and_list_task(monkeypatch: pytest.MonkeyPatch) -> None:
    client = build_client()
    user, project = build_project(client)
    monkeypatch.setattr(TASK_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        "/api/tasks",
        headers={"X-TM-User-Id": user["id"]},
        json={
            "project_id": project["id"],
            "title": "测试任务",
            "input_json": {"step_delay_seconds": 0},
        },
    )

    assert response.status_code == 201
    task = response.json()
    assert task["status"] == "queued"
    assert task["phase"] == "preparing"
    assert task["celery_task_id"] == "celery-test-id"

    list_response = client.get("/api/tasks", headers={"X-TM-User-Id": user["id"]})
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [task["id"]]


def test_user_cannot_access_other_project_task(monkeypatch: pytest.MonkeyPatch) -> None:
    client = build_client()
    owner, project = build_project(client)
    other = create_user(client, "phase2-other@example.com")
    monkeypatch.setattr(TASK_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    response = client.post(
        "/api/tasks",
        headers={"X-TM-User-Id": owner["id"]},
        json={"project_id": project["id"], "title": "隔离任务"},
    )
    assert response.status_code == 201

    forbidden_response = client.get(
        f"/api/tasks/{response.json()['id']}",
        headers={"X-TM-User-Id": other["id"]},
    )

    assert forbidden_response.status_code == 404


def test_cancel_sets_prefixed_redis_key(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeRedis.reset()
    client = build_client()
    user, project = build_project(client)
    monkeypatch.setattr(TASK_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    monkeypatch.setattr("tm_shared.redis.Redis", FakeRedis)
    task_response = client.post(
        "/api/tasks",
        headers={"X-TM-User-Id": user["id"]},
        json={"project_id": project["id"], "title": "取消任务"},
    )
    assert task_response.status_code == 201
    job_id = task_response.json()["id"]

    response = client.post(f"/api/tasks/{job_id}/cancel", headers={"X-TM-User-Id": user["id"]})

    assert response.status_code == 200
    settings = Settings(TM_REDIS_KEY_PREFIX="tm:web:test")
    assert FakeRedis.values[task_cancel_key(settings, job_id)] == "1"


def test_failed_task_can_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeRedis.reset()
    client = build_client()
    user, project = build_project(client)
    monkeypatch.setattr(TASK_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    monkeypatch.setattr("tm_shared.redis.Redis", FakeRedis)
    task_response = client.post(
        "/api/tasks",
        headers={"X-TM-User-Id": user["id"]},
        json={"project_id": project["id"], "title": "失败任务"},
    )
    assert task_response.status_code == 201
    job_id = task_response.json()["id"]
    mark_task_failed(client, job_id)

    response = client.post(f"/api/tasks/{job_id}/retry", headers={"X-TM-User-Id": user["id"]})

    assert response.status_code == 200
    task = response.json()
    assert task["status"] == "retrying"
    assert task["phase"] == "preparing"
    assert task["error_message"] is None
    assert task_cancel_key(Settings(TM_REDIS_KEY_PREFIX="tm:web:test"), job_id) in FakeRedis.deleted


def test_retry_rejects_non_failed_task(monkeypatch: pytest.MonkeyPatch) -> None:
    client = build_client()
    user, project = build_project(client)
    monkeypatch.setattr(TASK_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    task_response = client.post(
        "/api/tasks",
        headers={"X-TM-User-Id": user["id"]},
        json={"project_id": project["id"], "title": "运行中任务"},
    )
    assert task_response.status_code == 201

    retry_response = client.post(
        f"/api/tasks/{task_response.json()['id']}/retry",
        headers={"X-TM-User-Id": user["id"]},
    )

    assert retry_response.status_code == 409


def test_sse_stream_sends_historical_events(monkeypatch: pytest.MonkeyPatch) -> None:
    client = build_client()
    user, project = build_project(client)
    monkeypatch.setattr("tm_shared.redis.Redis", FakeRedis)
    job_id = create_event_task(client, user["id"], project["id"])

    with client.stream(
        "GET",
        f"/api/tasks/{job_id}/events?history_only=true",
        headers={"X-TM-User-Id": user["id"]},
    ) as response:
        assert response.status_code == 200
        first_line = next(response.iter_lines())
        assert "历史事件" in first_line


def test_redis_keys_include_prefix() -> None:
    settings = Settings(TM_REDIS_KEY_PREFIX="tm:test")
    job_id = "job-1"

    assert task_event_stream_key(settings, job_id) == "tm:test:tasks:job-1:events"
    assert task_cancel_key(settings, job_id) == "tm:test:tasks:job-1:cancel"
