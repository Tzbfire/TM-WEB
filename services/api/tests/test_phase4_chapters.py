"""Phase 4 章节 API 测试。"""

from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user
from tm_domain.schemas import DesignEntityCreate, GenerateTaskCreate

from tm_domain import services


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_chapter(client: TestClient, user_id: str, project_id: str) -> str:
    """直接创建测试章节 metadata 与版本。"""

    session_factory = cast(Any, client.app).state.session_factory
    session = session_factory()
    try:
        services.create_design_entity(
            session,
            UUID(user_id),
            UUID(project_id),
            "world-rules",
            DesignEntityCreate(name="基础规则", payload_json={"source": "test"}),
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
        return str(chapter.id)
    finally:
        session.close()


def test_chapter_list_detail_and_versions_do_not_return_body_fields() -> None:
    """章节 API 只返回 metadata，不返回普通正文字段。"""

    client = build_client()
    user = create_user(client, "phase4-chapter@example.com")
    project = create_project(client, user["id"])
    chapter_id = _create_chapter(client, user["id"], project["id"])

    list_response = client.get(
        f"/api/projects/{project['id']}/chapters",
        headers=_headers(user["id"]),
    )
    assert list_response.status_code == 200
    chapters = list_response.json()
    assert [item["id"] for item in chapters] == [chapter_id]
    assert chapters[0]["storage_key"].endswith(".md")
    assert "content" not in chapters[0]
    assert "body" not in chapters[0]

    detail_response = client.get(
        f"/api/projects/{project['id']}/chapters/{chapter_id}",
        headers=_headers(user["id"]),
    )
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["id"] == chapter_id
    assert detail["versions"][0]["version_number"] == 1
    assert detail["versions"][0]["content_hash"] == "chapter-hash"
    assert "content" not in detail
    assert "body" not in detail

    versions_response = client.get(
        f"/api/projects/{project['id']}/chapters/{chapter_id}/versions",
        headers=_headers(user["id"]),
    )
    assert versions_response.status_code == 200
    versions = versions_response.json()
    assert len(versions) == 1
    assert "content" not in versions[0]
    assert "body" not in versions[0]


def test_other_user_cannot_access_chapter() -> None:
    """用户不能读取其他用户项目的章节 metadata。"""

    client = build_client()
    owner = create_user(client, "phase4-chapter-owner@example.com")
    other = create_user(client, "phase4-chapter-other@example.com")
    project = create_project(client, owner["id"])
    chapter_id = _create_chapter(client, owner["id"], project["id"])

    response = client.get(
        f"/api/projects/{project['id']}/chapters/{chapter_id}",
        headers=_headers(other["id"]),
    )

    assert response.status_code == 403
