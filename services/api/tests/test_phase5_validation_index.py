"""Phase 5 校验与索引测试。"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user
from tm_domain.schemas import TaskCreate

from tm_domain import services

INDEX_DELAY_PATH = "tm_api.routes.index.run_index_rebuild_job.delay"


class FakeAsyncResult:
    """测试 Celery async result。"""

    id = "phase5-index-celery-id"


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_design_seed(client: TestClient, user_id: str, project_id: str) -> None:
    """创建通过门控所需的设计资料。"""

    response = client.post(
        f"/api/projects/{project_id}/design/world-rules",
        headers=_headers(user_id),
        json={"name": "基础规则", "payload_json": {"source": "test"}},
    )
    assert response.status_code == 201


def _create_chapter_job(client: TestClient, user_id: str, project_id: str) -> str:
    """直接创建章节生成任务。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.create_task(
            session,
            UUID(user_id),
            TaskCreate(
                project_id=UUID(project_id),
                job_type="generate_chapter",
                title="测试章节",
                input_json={"artifact_type": "chapters", "chapter_index": 1},
            ),
        )
        session.commit()
        return str(job.id)
    finally:
        session.close()


def _create_generated_chapter(client: TestClient, job_id: str) -> None:
    """直接写入章节 metadata 与版本。"""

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
        services.create_generated_result_for_job(
            session,
            job,
            storage_key="projects/test/generated/chapter.md",
            content_hash="chapter-hash-for-test",
            payload_json={"summary": "章节摘要"},
        )
        session.commit()
    finally:
        session.close()


def test_validation_results_are_written_by_generation_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """生成门控写入校验结果。"""

    client = build_client()
    user = create_user(client, "phase5-validation@example.com")
    project = create_project(client, user["id"])
    _create_design_seed(client, user["id"], project["id"])
    monkeypatch.setattr(
        "tm_api.routes.generate.run_generation_job.delay",
        lambda _job_id: FakeAsyncResult(),
    )

    task_response = client.post(
        f"/api/projects/{project['id']}/generate/outlines/tasks",
        headers=_headers(user["id"]),
        json={"title": "门控通过", "input_json": {"token_budget": 128000}},
    )
    assert task_response.status_code == 201

    response = client.get(
        f"/api/projects/{project['id']}/validation/results",
        headers=_headers(user["id"]),
    )
    assert response.status_code == 200
    results = response.json()
    assert {item["check_type"] for item in results} >= {"required_design", "token_budget"}
    assert all(item["status"] == "passed" for item in results)


def test_index_rebuild_api_enqueues_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    """索引重建 API 只创建后台任务并派发 Celery。"""

    client = build_client()
    user = create_user(client, "phase5-index@example.com")
    project = create_project(client, user["id"])
    monkeypatch.setattr(INDEX_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        f"/api/projects/{project['id']}/index/rebuild",
        headers=_headers(user["id"]),
    )

    assert response.status_code == 201
    task = response.json()
    assert task["job_type"] == services.REBUILD_INDEX_JOB_TYPE
    assert task["status"] == "queued"
    assert task["celery_task_id"] == "phase5-index-celery-id"


def test_rebuild_project_index_writes_items_and_chunks() -> None:
    """worker 索引重建写入 index_items 与 chapter_chunks。"""

    client = build_client()
    user = create_user(client, "phase5-worker-index@example.com")
    project = create_project(client, user["id"])
    job_id = _create_chapter_job(client, user["id"], project["id"])
    _create_generated_chapter(client, job_id)

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.create_index_rebuild_task(session, UUID(user["id"]), UUID(project["id"]))
        result = services.rebuild_project_index(session, job)
        session.commit()
    finally:
        session.close()

    assert result == {"index_items": 1, "chapter_chunks": 1}
    items_response = client.get(
        f"/api/projects/{project['id']}/index/items",
        headers=_headers(user["id"]),
    )
    assert items_response.status_code == 200
    items = items_response.json()
    assert len(items) == 1
    assert items[0]["title"] == "测试章节"
    assert items[0]["storage_key"] == "projects/test/generated/chapter.md"
    assert "content" not in items[0]
    assert "body" not in items[0]


def test_other_user_cannot_access_validation_or_index() -> None:
    """用户不能访问其他项目的校验和索引。"""

    client = build_client()
    owner = create_user(client, "phase5-validation-owner@example.com")
    other = create_user(client, "phase5-validation-other@example.com")
    project = create_project(client, owner["id"])

    validation_response = client.get(
        f"/api/projects/{project['id']}/validation/results",
        headers=_headers(other["id"]),
    )
    index_response = client.get(
        f"/api/projects/{project['id']}/index/items",
        headers=_headers(other["id"]),
    )

    assert validation_response.status_code == 403
    assert index_response.status_code == 403
