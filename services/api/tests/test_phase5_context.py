"""Phase 5 上下文包与事实快照测试。"""

from test_phase1_design import create_project
from test_phase1_projects import build_client, create_user


def _headers(user_id: str) -> dict[str, str]:
    """构造认证 headers。"""

    return {"X-TM-User-Id": user_id}


def test_create_context_package_reuses_same_source() -> None:
    """相同来源重复打包复用已有成功上下文包。"""

    client = build_client()
    user = create_user(client, "phase5-context@example.com")
    project = create_project(client, user["id"])
    seed_response = client.post(
        f"/api/projects/{project['id']}/design/characters",
        headers=_headers(user["id"]),
        json={"name": "主角", "description": "测试角色", "payload_json": {"role": "hero"}},
    )
    assert seed_response.status_code == 201

    first_response = client.post(
        f"/api/projects/{project['id']}/context/packages",
        headers=_headers(user["id"]),
        json={
            "scope_type": "project",
            "generation_type": "outline",
            "payload_json": {"source": "test"},
        },
    )
    second_response = client.post(
        f"/api/projects/{project['id']}/context/packages",
        headers=_headers(user["id"]),
        json={
            "scope_type": "project",
            "generation_type": "outline",
            "payload_json": {"source": "test"},
        },
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    first = first_response.json()
    second = second_response.json()
    assert second["id"] == first["id"]
    assert first["context_id"].startswith("ctx_")
    assert first["source_hash"]
    assert first["token_estimate"] > 0
    assert first["storage_key"].endswith(f"{first['context_id']}.json")
    assert "content" not in first
    assert "body" not in first

    list_response = client.get(
        f"/api/projects/{project['id']}/context/packages",
        headers=_headers(user["id"]),
    )
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [first["id"]]


def test_create_fact_snapshot_increments_version() -> None:
    """事实快照版本随创建次数递增。"""

    client = build_client()
    user = create_user(client, "phase5-facts@example.com")
    project = create_project(client, user["id"])
    seed_response = client.post(
        f"/api/projects/{project['id']}/design/world-rules",
        headers=_headers(user["id"]),
        json={"name": "灵气规则", "payload_json": {"category": "magic"}},
    )
    assert seed_response.status_code == 201

    first_response = client.post(
        f"/api/projects/{project['id']}/facts/snapshots",
        headers=_headers(user["id"]),
        json={"payload_json": {"source": "test"}},
    )
    second_response = client.post(
        f"/api/projects/{project['id']}/facts/snapshots",
        headers=_headers(user["id"]),
        json={"payload_json": {"source": "test"}},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 201
    first = first_response.json()
    second = second_response.json()
    assert first["snapshot_version"] == 1
    assert second["snapshot_version"] == 2
    assert first["fact_count"] == 1
    assert second["fact_count"] == 1
    assert "content" not in first
    assert "body" not in first

    list_response = client.get(
        f"/api/projects/{project['id']}/facts/snapshots",
        headers=_headers(user["id"]),
    )
    assert list_response.status_code == 200
    assert [item["snapshot_version"] for item in list_response.json()] == [2, 1]


def test_other_user_cannot_access_context_or_facts() -> None:
    """用户不能访问其他项目的上下文与事实快照。"""

    client = build_client()
    owner = create_user(client, "phase5-context-owner@example.com")
    other = create_user(client, "phase5-context-other@example.com")
    project = create_project(client, owner["id"])

    context_response = client.get(
        f"/api/projects/{project['id']}/context/packages",
        headers=_headers(other["id"]),
    )
    facts_response = client.get(
        f"/api/projects/{project['id']}/facts/snapshots",
        headers=_headers(other["id"]),
    )

    assert context_response.status_code == 403
    assert facts_response.status_code == 403
