"""Phase 3 Prompt API 测试。"""

from test_phase1_projects import build_client, create_user


def test_prompt_list_detail_version_and_test_run() -> None:
    """验证 Prompt 列表、详情、版本和 fake 测试运行。"""

    client = build_client()
    user = create_user(client, "prompt-user@example.com")
    headers = {"X-TM-User-Id": user["id"]}

    sync_response = client.post("/api/prompts/sync-builtins")
    assert sync_response.status_code == 200

    list_response = client.get("/api/prompts")
    assert list_response.status_code == 200
    prompts = list_response.json()
    assert len(prompts) == 15
    first_prompt = prompts[0]
    assert first_prompt["current_version"] == "1.0.0"

    detail_response = client.get(f"/api/prompts/{first_prompt['id']}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["current_version_content"]
    assert len(detail["versions"]) == 1

    version_response = client.post(
        f"/api/prompts/{first_prompt['id']}/versions",
        json={
            "version": "1.0.1",
            "content": "Phase 3 测试版本",
            "payload_json": {"source": "test"},
        },
    )
    assert version_response.status_code == 201
    assert version_response.json()["version"] == "1.0.1"

    test_response = client.post(
        f"/api/prompts/{first_prompt['id']}/test-runs",
        headers=headers,
        json={"input_json": {"sample": "测试输入"}},
    )
    assert test_response.status_code == 201
    test_run = test_response.json()
    assert test_run["status"] == "succeeded"
    assert test_run["result"]["output_text"].startswith("[fake:fake-model]")
    assert test_run["result"]["total_tokens"] > 0

    history_response = client.get("/api/prompt-tests", headers=headers)
    assert history_response.status_code == 200
    assert [item["id"] for item in history_response.json()] == [test_run["id"]]

    usage_response = client.get("/api/ai/usage", headers=headers)
    assert usage_response.status_code == 200
    usage = usage_response.json()
    assert usage["total_tokens"] == test_run["result"]["total_tokens"]
    assert usage["records"][0]["purpose"] == "prompt_test"
