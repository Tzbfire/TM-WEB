"""Phase 4 Generate API 测试。"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user

from tm_domain import services

GENERATE_DELAY_PATH = "tm_api.routes.generate.run_generation_job.delay"


class FakeAsyncResult:
    """测试 Celery async result。"""

    id = "phase4-celery-id"


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_design_seed(client: TestClient, user_id: str, project_id: str) -> None:
    """创建通过 GenerationGate 所需的设计资料。"""

    response = client.post(
        f"/api/projects/{project_id}/design/world-rules",
        headers=_headers(user_id),
        json={"name": "基础世界规则", "payload_json": {"source": "test"}},
    )
    assert response.status_code == 201


def _create_generated_result(
    client: TestClient,
    job_id: str,
    storage_key: str = "projects/test/generated/result.md",
) -> str:
    """直接写入测试生成结果 metadata。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.update_task_progress(
            session,
            UUID(job_id),
            status="running",
            phase="persisting",
            percent=95,
        )
        artifact = services.create_generated_result_for_job(
            session,
            job,
            storage_key=storage_key,
            content_hash="hash-for-test",
            payload_json={"summary": "测试生成结果"},
        )
        services.update_task_progress(
            session,
            UUID(job_id),
            status="succeeded",
            phase="done",
            percent=100,
            result_json={"artifact_id": str(artifact.id)},
        )
        session.commit()
        return str(artifact.id)
    finally:
        session.close()


def test_create_generate_task_enqueues_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    """创建生成任务只入队 Celery，不同步生成内容。"""

    client = build_client()
    user = create_user(client, "phase4-generate@example.com")
    project = create_project(client, user["id"])
    _create_design_seed(client, user["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        f"/api/projects/{project['id']}/generate/outlines/tasks",
        headers=_headers(user["id"]),
        json={"title": "测试大纲", "input_json": {"source": "web"}},
    )

    assert response.status_code == 201
    task = response.json()
    assert task["job_type"] == "generate_outline"
    assert task["status"] == "queued"
    assert task["celery_task_id"] == "phase4-celery-id"
    assert task["input_json"]["artifact_type"] == "outlines"

    artifacts_response = client.get(
        f"/api/projects/{project['id']}/generate/outlines",
        headers=_headers(user["id"]),
    )
    assert artifacts_response.status_code == 200
    assert artifacts_response.json() == []


def test_generation_gate_failure_does_not_enqueue(monkeypatch: pytest.MonkeyPatch) -> None:
    """门控失败时不启动生成任务。"""

    client = build_client()
    user = create_user(client, "phase4-gate-failed@example.com")
    project = create_project(client, user["id"])
    enqueued: list[str] = []

    def fake_delay(job_id: str) -> FakeAsyncResult:
        enqueued.append(job_id)
        return FakeAsyncResult()

    monkeypatch.setattr(GENERATE_DELAY_PATH, fake_delay)

    response = client.post(
        f"/api/projects/{project['id']}/generate/outlines/tasks",
        headers=_headers(user["id"]),
        json={"title": "缺少设计资料", "input_json": {"source": "web"}},
    )

    assert response.status_code == 409
    assert "项目缺少必要设计资料" in response.json()["detail"]
    assert enqueued == []


def test_list_generate_artifacts_keeps_subtype_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    """生成结果列表保留分卷等 subtype metadata 字段。"""

    client = build_client()
    user = create_user(client, "phase4-volume@example.com")
    project = create_project(client, user["id"])
    _create_design_seed(client, user["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    task_response = client.post(
        f"/api/projects/{project['id']}/generate/volumes/tasks",
        headers=_headers(user["id"]),
        json={"title": "第一卷", "input_json": {"volume_index": 2}},
    )
    assert task_response.status_code == 201
    artifact_id = _create_generated_result(client, task_response.json()["id"])

    list_response = client.get(
        f"/api/projects/{project['id']}/generate/volumes",
        headers=_headers(user["id"]),
    )

    assert list_response.status_code == 200
    artifacts = list_response.json()
    assert [item["id"] for item in artifacts] == [artifact_id]
    assert artifacts[0]["volume_index"] == 2
    assert artifacts[0]["storage_key"] == "projects/test/generated/result.md"
    assert "content" not in artifacts[0]
    assert "body" not in artifacts[0]


def test_other_user_cannot_access_generate_artifacts(monkeypatch: pytest.MonkeyPatch) -> None:
    """用户不能读取其他用户项目的生成结果。"""

    client = build_client()
    owner = create_user(client, "phase4-owner@example.com")
    other = create_user(client, "phase4-other@example.com")
    project = create_project(client, owner["id"])
    _create_design_seed(client, owner["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())
    task_response = client.post(
        f"/api/projects/{project['id']}/generate/blueprints/tasks",
        headers=_headers(owner["id"]),
        json={"title": "蓝图", "input_json": {"blueprint_type": "short"}},
    )
    assert task_response.status_code == 201
    _create_generated_result(client, task_response.json()["id"])

    response = client.get(
        f"/api/projects/{project['id']}/generate/blueprints",
        headers=_headers(other["id"]),
    )

    assert response.status_code == 403
