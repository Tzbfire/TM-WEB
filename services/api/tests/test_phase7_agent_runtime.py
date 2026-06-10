"""Phase 7 Agent 工具运行时 API 测试。"""

from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user

from tm_domain import services

AGENT_DELAY_PATH = "tm_api.routes.agent.run_agent_runtime_job.delay"


class FakeAsyncResult:
    """测试 Celery async result。"""

    id = "phase7-celery-id"


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def _create_agent_run(
    client: TestClient,
    user_id: str,
    project_id: str,
    input_json: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """创建测试 Agent run。"""

    response = client.post(
        "/api/agent/runs",
        headers=_headers(user_id),
        json={
            "project_id": project_id,
            "title": "测试 Agent",
            "mode": "writer",
            "input_json": input_json or {},
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data, dict)
    return data


def test_create_agent_run_enqueues_celery(monkeypatch: pytest.MonkeyPatch) -> None:
    """创建 Agent run 会入队并记录初始事件。"""

    client = build_client()
    user = create_user(client, "phase7-create@example.com")
    project = create_project(client, user["id"])
    enqueued: list[str] = []

    def fake_delay(run_id: str) -> FakeAsyncResult:
        enqueued.append(run_id)
        return FakeAsyncResult()

    monkeypatch.setattr(AGENT_DELAY_PATH, fake_delay)

    run = _create_agent_run(client, user["id"], project["id"])

    assert run["status"] == "queued"
    assert run["project_id"] == project["id"]
    assert run["events"][0]["type"] == "thinking"
    assert enqueued == [run["id"]]


def test_other_user_cannot_read_agent_run(monkeypatch: pytest.MonkeyPatch) -> None:
    """用户不能读取其他用户项目内的 Agent run。"""

    client = build_client()
    owner = create_user(client, "phase7-owner@example.com")
    other = create_user(client, "phase7-other@example.com")
    project = create_project(client, owner["id"])
    monkeypatch.setattr(AGENT_DELAY_PATH, lambda _run_id: FakeAsyncResult())
    run = _create_agent_run(client, owner["id"], project["id"])

    response = client.get(f"/api/agent/runs/{run['id']}", headers=_headers(other["id"]))

    assert response.status_code == 404


def test_agent_read_cycle_records_read_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    """Agent 首轮只读周期会记录 tool call 和 tool result。"""

    client = build_client()
    user = create_user(client, "phase7-read@example.com")
    project = create_project(client, user["id"])
    monkeypatch.setattr(AGENT_DELAY_PATH, lambda _run_id: FakeAsyncResult())
    run = _create_agent_run(client, user["id"], project["id"])
    app = client.app
    assert isinstance(app, FastAPI)
    session_factory = app.state.session_factory
    session = session_factory()
    try:
        services.run_agent_read_cycle(session, UUID(run["id"]))
        session.commit()
    finally:
        session.close()

    detail_response = client.get(f"/api/agent/runs/{run['id']}", headers=_headers(user["id"]))

    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["status"] == "succeeded"
    assert detail["tool_calls"][0]["tool_name"] == "project.summary"
    assert detail["tool_calls"][0]["results"][0]["status"] == "succeeded"


def test_write_tool_requires_confirm_before_apply(monkeypatch: pytest.MonkeyPatch) -> None:
    """写工具未确认前只生成 preview，确认后才创建设计实体。"""

    client = build_client()
    user = create_user(client, "phase7-confirm@example.com")
    project = create_project(client, user["id"])
    monkeypatch.setattr(AGENT_DELAY_PATH, lambda _run_id: FakeAsyncResult())
    run = _create_agent_run(client, user["id"], project["id"])

    message_response = client.post(
        f"/api/agent/runs/{run['id']}/messages",
        headers=_headers(user["id"]),
        json={
            "role": "assistant",
            "content": (
                '<tool_call name="design.create">'
                '{"entity_type":"characters","name":"预览角色","payload_json":{"role":"hero"}}'
                "</tool_call>"
            ),
            "payload_json": {},
        },
    )

    assert message_response.status_code == 200
    waiting_run = message_response.json()
    tool_call = waiting_run["tool_calls"][0]
    assert waiting_run["status"] == "waiting_confirm"
    assert tool_call["status"] == "waiting_confirm"

    list_before = client.get(
        f"/api/projects/{project['id']}/design/characters",
        headers=_headers(user["id"]),
    )
    assert list_before.status_code == 200
    assert list_before.json() == []

    confirm_response = client.post(
        f"/api/agent/runs/{run['id']}/tool-calls/{tool_call['id']}/confirm",
        headers=_headers(user["id"]),
        json={"comment": "确认创建", "payload_json": {}},
    )

    assert confirm_response.status_code == 200
    confirmed_run = confirm_response.json()
    assert confirmed_run["status"] == "succeeded"
    assert confirmed_run["tool_calls"][0]["status"] == "applied"

    list_after = client.get(
        f"/api/projects/{project['id']}/design/characters",
        headers=_headers(user["id"]),
    )
    assert list_after.status_code == 200
    assert [item["name"] for item in list_after.json()] == ["预览角色"]


def test_reject_tool_call_does_not_apply(monkeypatch: pytest.MonkeyPatch) -> None:
    """拒绝 Tool call 不会执行写入。"""

    client = build_client()
    user = create_user(client, "phase7-reject@example.com")
    project = create_project(client, user["id"])
    monkeypatch.setattr(AGENT_DELAY_PATH, lambda _run_id: FakeAsyncResult())
    run = _create_agent_run(client, user["id"], project["id"])

    message_response = client.post(
        f"/api/agent/runs/{run['id']}/messages",
        headers=_headers(user["id"]),
        json={
            "role": "assistant",
            "content": (
                'CHANGES {"tool_name":"design.create",'
                '"arguments":{"entity_type":"characters","name":"拒绝角色"}}'
            ),
            "payload_json": {},
        },
    )
    assert message_response.status_code == 200
    tool_call = message_response.json()["tool_calls"][0]

    reject_response = client.post(
        f"/api/agent/runs/{run['id']}/tool-calls/{tool_call['id']}/reject",
        headers=_headers(user["id"]),
        json={"comment": "拒绝", "payload_json": {}},
    )

    assert reject_response.status_code == 200
    assert reject_response.json()["tool_calls"][0]["status"] == "rejected"
    list_response = client.get(
        f"/api/projects/{project['id']}/design/characters",
        headers=_headers(user["id"]),
    )
    assert list_response.status_code == 200
    assert list_response.json() == []
