"""Phase 6 章节 AutoRewrite 与版本恢复测试。"""

from typing import Any, cast
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user
from test_phase6_chapter_generation import FakeAsyncResult, FakeRedisFactory
from tm_domain.schemas import ChapterRewriteCreate, DesignEntityCreate, GenerateTaskCreate
from tm_shared.config import get_settings
from tm_worker import tasks as worker_tasks

from tm_domain import models, services

GENERATE_DELAY_PATH = "tm_api.routes.tasks.run_generation_job.delay"


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_chapter_with_versions(
    client: TestClient, user_id: str, project_id: str
) -> tuple[str, str]:
    """直接创建带两个版本的章节 metadata。"""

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
            storage_key=f"projects/{project_id}/chapters/first.md",
            content_hash="chapter-hash-v1",
            payload_json={"summary": "第一版"},
        )
        second = models.ChapterVersion(
            chapter_id=chapter.id,
            version_number=2,
            storage_key=f"projects/{project_id}/chapters/second.md",
            content_hash="chapter-hash-v2",
            payload_json={"summary": "第二版", "usage": {"total_tokens": 12}},
        )
        chapter.storage_key = second.storage_key
        chapter.content_hash = second.content_hash
        chapter.payload_json = second.payload_json
        session.add(second)
        session.commit()
        return str(chapter.id), str(second.id)
    finally:
        session.close()


def test_create_chapter_rewrite_task_enqueues_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    """手动 AutoRewrite 会创建 rewrite_chapter 任务。"""

    client = build_client()
    user = create_user(client, "phase6-rewrite@example.com")
    project = create_project(client, user["id"])
    chapter_id, version_id = _create_chapter_with_versions(client, user["id"], project["id"])
    monkeypatch.setattr(GENERATE_DELAY_PATH, lambda _job_id: FakeAsyncResult())

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/rewrite",
        headers=_headers(user["id"]),
        json={"source_version_id": version_id, "rewrite_type": "dialogue"},
    )

    assert response.status_code == 201
    task = response.json()
    assert task["job_type"] == services.CHAPTER_REWRITE_JOB_TYPE
    assert task["input_json"]["source_version_id"] == version_id
    assert task["input_json"]["rewrite_type"] == "dialogue"
    assert task["input_json"]["user_id"] == user["id"]


def test_invalid_rewrite_type_returns_conflict(monkeypatch: pytest.MonkeyPatch) -> None:
    """无效改写类型返回 409 且不入队。"""

    client = build_client()
    user = create_user(client, "phase6-rewrite-invalid@example.com")
    project = create_project(client, user["id"])
    chapter_id, version_id = _create_chapter_with_versions(client, user["id"], project["id"])
    enqueued: list[str] = []

    def fake_delay(job_id: str) -> FakeAsyncResult:
        enqueued.append(job_id)
        return FakeAsyncResult()

    monkeypatch.setattr(GENERATE_DELAY_PATH, fake_delay)

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/rewrite",
        headers=_headers(user["id"]),
        json={"source_version_id": version_id, "rewrite_type": "unknown"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "改写类型无效"
    assert enqueued == []


def test_worker_rewrite_appends_version_and_diff_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    """worker 执行 AutoRewrite 会追加版本并记录 diff metadata。"""

    client = build_client()
    user = create_user(client, "phase6-rewrite-worker@example.com")
    project = create_project(client, user["id"])
    chapter_id, version_id = _create_chapter_with_versions(client, user["id"], project["id"])
    redis_factory = FakeRedisFactory()
    monkeypatch.setattr(worker_tasks, "create_redis_client", redis_factory)

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        job = services.create_chapter_rewrite_task(
            session,
            UUID(user["id"]),
            UUID(project["id"]),
            UUID(chapter_id),
            ChapterRewriteCreate(source_version_id=UUID(version_id), rewrite_type="polish"),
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
        assert len(versions) == 3
        assert versions[0].payload_json["operation"] == "rewrite"
        assert versions[0].payload_json["rewrite_type"] == "polish"
        assert versions[0].payload_json["source_version_id"] == version_id
        assert versions[0].payload_json["diff"]["changed"] is True
        assert versions[0].storage_key is not None
        assert versions[0].storage_key.endswith("-rewrite.md")
        usages = session.query(models.UsageRecord).filter_by(project_id=UUID(project["id"])).all()
        assert len(usages) == 1
        assert usages[0].purpose == services.CHAPTER_REWRITE_JOB_TYPE
    finally:
        session.close()


def test_restore_chapter_version_updates_pointer_without_body_fields() -> None:
    """恢复历史版本只更新 metadata 指针，不返回普通正文字段。"""

    client = build_client()
    user = create_user(client, "phase6-restore@example.com")
    project = create_project(client, user["id"])
    chapter_id, _version_id = _create_chapter_with_versions(client, user["id"], project["id"])

    versions_response = client.get(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/versions",
        headers=_headers(user["id"]),
    )
    assert versions_response.status_code == 200
    old_version = versions_response.json()[-1]

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/versions/{old_version['id']}/restore",
        headers=_headers(user["id"]),
    )

    assert response.status_code == 200
    detail = response.json()
    assert detail["storage_key"] == old_version["storage_key"]
    assert detail["content_hash"] == old_version["content_hash"]
    assert detail["payload_json"]["restored_from_version_id"] == old_version["id"]
    assert len(detail["versions"]) == 2
    assert "content" not in detail
    assert "body" not in detail


def test_other_user_cannot_restore_chapter_version() -> None:
    """用户不能恢复其他用户项目的章节版本。"""

    client = build_client()
    owner = create_user(client, "phase6-restore-owner@example.com")
    other = create_user(client, "phase6-restore-other@example.com")
    project = create_project(client, owner["id"])
    chapter_id, version_id = _create_chapter_with_versions(client, owner["id"], project["id"])

    response = client.post(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/versions/{version_id}/restore",
        headers=_headers(other["id"]),
    )

    assert response.status_code == 403
