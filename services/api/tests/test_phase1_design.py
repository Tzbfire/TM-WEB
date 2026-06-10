"""Phase 1 设计实体测试。"""

from typing import Any

from fastapi.testclient import TestClient
from test_phase1_projects import build_client, create_user


def create_project(client: TestClient, user_id: str) -> dict[str, Any]:
    """创建测试项目。"""

    response = client.post(
        "/api/projects",
        headers={"X-TM-User-Id": user_id},
        json={"name": "设计实体项目"},
    )
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data, dict)
    return data


def test_design_entity_crud() -> None:
    client = build_client()
    user = create_user(client, "designer@example.com")
    project = create_project(client, user["id"])
    base_url = f"/api/projects/{project['id']}/design/characters"

    create_response = client.post(
        base_url,
        headers={"X-TM-User-Id": user["id"]},
        json={"name": "主角", "payload_json": {"role": "hero"}},
    )
    assert create_response.status_code == 201
    entity = create_response.json()
    assert entity["name"] == "主角"

    list_response = client.get(base_url, headers={"X-TM-User-Id": user["id"]})
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [entity["id"]]

    update_response = client.patch(
        f"{base_url}/{entity['id']}",
        headers={"X-TM-User-Id": user["id"]},
        json={"name": "主角新版"},
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "主角新版"

    delete_response = client.delete(
        f"{base_url}/{entity['id']}",
        headers={"X-TM-User-Id": user["id"]},
    )
    assert delete_response.status_code == 204

    get_response = client.get(f"{base_url}/{entity['id']}", headers={"X-TM-User-Id": user["id"]})
    assert get_response.status_code == 404
