"""Phase 6 章节正文生成 API 与 worker 测试。"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user
from tm_domain.schemas import ChapterGenerateCreate, DesignEntityCreate, GenerateTaskCreate
from tm_shared.config import get_settings
from tm_worker import tasks as worker_tasks

from tm_domain import models, services

GENERATE_DELAY_PATH = "tm_api.routes.tasks.run_generation_job.delay"


class FakeAsyncResult:
    """测试 Celery async result。"""

    id = "phase6-celery-id"


class FakeRedisClient:
    """测试 Redis client。"""

    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, str]]] = []

    def get(self, _key: str) -> str | None:
        return None

    def xadd(
        self,
        key: str,
        fields: dict[str, str],
        maxlen: int,
        approximate: bool,
    ) -> None:
        self.events.append((key, fields))

    def close(self) -> None:
        return None


class FakeRedisFactory:
    """复用同一个 Redis client 以便断言事件。"""

    def __init__(self) -> None:
        self.client = FakeRedisClient()

    def __call__(self, _settings: object) -> FakeRedisClient:
        return self.client


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_chapter_with_plan(client: TestClient, user_id: str, project_id: str) -> tuple[str, str]:
    """直接创建带章节规划的测试章节 metadata。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        services.create_design_entity(
            session,
            UUID(user_id),
            UUID(project_id),
            "world-rules",
            DesignEntityCreate(name="基础规则", payload_json={"source": "phase6"}),
        )
        plan_job = services.create_generate_task(
            session,
            UUID(user_id),
            UUID(project_id),
            "chapter-plans",
            GenerateTaskCreate(title="章节规划", input_json={"chapter_index": 1}),
        )
        plan = services.create_generated_result_for_job(
            session,
            plan_job,
            storage_key=f"projects/{project_id}/generated/{plan_job.id}.md",
            content_hash="chapter-plan-hash",
            payload_json={"summary": "章节规划"},
        )
        job = services.create_generate_task(
            session,
            UUID(user_id),
            UUID(project_id),
            "chapters",
            GenerateTaskCreate(
                title="第一章",
                input_json={"chapter_index": 1, "chapter_plan_id": str(plan.id)},
            ),
        )
        chapter = services.create_generated_result_for_job(
            session,
            job,
            storage_key=f"projects/{project_id}/generated/{job.id}.md",
            content_hash="chapter-hash",
            payload_json={"summary": "章节摘要"},
        )
        session.commit()
        return str(chapter.id), str(plan.id)
    finally:
        session.close()


def test_create_chapter_generate_task_enqueues_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    """创建章节正文生成任务只入队 Celery，不同步写正文版本。"""

    client = build_client()
    user = create_user(client, "phase6-generate@example.com")
    project = create_project(client, user["id"])
    chapter_id, plan_id = _create_chapter_with_plan(client, user["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/generate",
        headers=_headers(user["id"]),
        json={
            "title": "生成第一章正文",
            "chapter_plan_id": plan_id,
            "auto_rewrite": True,
            "input_json": {"source": "test"},
        },
    )

    assert response.status_code == 201
    task = response.json()
    assert task["job_type"] == services.CHAPTER_BODY_JOB_TYPE
    assert task["status"] == "queued"
    assert task["celery_task_id"] == "phase6-celery-id"
    assert task["input_json"]["chapter_id"] == chapter_id
    assert task["input_json"]["user_id"] == user["id"]
    assert task["input_json"]["auto_rewrite"] is True

    detail_response = client.get(
        f"/api/projects/{project['id']}/chapters/{chapter_id}",
        headers=_headers(user["id"]),
    )
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert len(detail["versions"]) == 1
    assert "content" not in detail
    assert "body" not in detail


def test_chapter_generate_gate_failure_does_not_enqueue(monkeypatch: pytest.MonkeyPatch) -> None:
    """缺少章节规划时正文生成不入队。"""

    client = build_client()
    user = create_user(client, "phase6-gate@example.com")
    project = create_project(client, user["id"])
    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        services.create_design_entity(
            session,
            UUID(user["id"]),
            UUID(project["id"]),
            "world-rules",
            DesignEntityCreate(name="基础规则", payload_json={"source": "phase6"}),
        )
        chapter = models.GeneratedChapter(
            project_id=UUID(project["id"]),
            title="无规划章节",
            status="draft",
            chapter_index=1,
            payload_json={},
        )
        session.add(chapter)
        session.commit()
        chapter_id = str(chapter.id)
    finally:
        session.close()
    enqueued: list[str] = []

    def fake_delay(job_id: str) -> FakeAsyncResult:
        enqueued.append(job_id)
        return FakeAsyncResult()

    monkeypatch.setattr(GENERATE_DELAY_PATH, fake_delay)

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/generate",
        headers=_headers(user["id"]),
        json={"input_json": {"source": "test"}},
    )

    assert response.status_code == 409
    assert "章节生成必须指定章节规划" in response.json()["detail"]
    assert enqueued == []


def test_other_user_cannot_create_chapter_generate_task(monkeypatch: pytest.MonkeyPatch) -> None:
    """用户不能为其他用户项目创建章节正文生成任务。"""

    client = build_client()
    owner = create_user(client, "phase6-owner@example.com")
    other = create_user(client, "phase6-other@example.com")
    project = create_project(client, owner["id"])
    chapter_id, plan_id = _create_chapter_with_plan(client, owner["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/generate",
        headers=_headers(other["id"]),
        json={"chapter_plan_id": plan_id, "input_json": {"source": "test"}},
    )

    assert response.status_code == 403


def test_worker_chapter_generation_writes_chunk_usage_validation_and_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """worker 执行正文生成会写入 chunk 事件、usage、validation 和新版本。"""

    client = build_client()
    user = create_user(client, "phase6-worker@example.com")
    project = create_project(client, user["id"])
    chapter_id, _plan_id = _create_chapter_with_plan(client, user["id"], project["id"])
    redis_factory = FakeRedisFactory()
    monkeypatch.setattr(worker_tasks, "create_redis_client", redis_factory)

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.create_chapter_generate_task(
            session,
            UUID(user["id"]),
            UUID(project["id"]),
            UUID(chapter_id),
            ChapterGenerateCreate(auto_rewrite=True, input_json={"source": "worker-test"}),
        )
        session.commit()
        result = worker_tasks._run_chapter_job(get_settings(), session, job)
        session.commit()

        assert result["status"] == "succeeded"
        versions = services.list_chapter_versions(
            session,
            UUID(user["id"]),
            UUID(project["id"]),
            UUID(chapter_id),
        )
        assert len(versions) == 2
        assert versions[0].payload_json["chunk_count"] >= 1
        assert versions[0].payload_json["usage"]["total_tokens"] > 0
        assert versions[0].storage_key is not None
        assert versions[0].storage_key.endswith("-body.md")

        events = session.query(models.GenerationEvent).filter_by(job_id=job.id).all()
        assert any(event.event_type == "chunk" for event in events)
        assert any(event.event_type == "done" for event in events)
        validations = session.query(models.ValidationResult).filter_by(
            project_id=UUID(project["id"]),
            target_type="chapter",
            target_id=UUID(chapter_id),
        ).all()
        assert len(validations) == 1
        usages = session.query(models.UsageRecord).filter_by(project_id=UUID(project["id"])).all()
        assert len(usages) == 1
        assert usages[0].user_id == UUID(user["id"])
        assert redis_factory.client.events
    finally:
        session.close()
