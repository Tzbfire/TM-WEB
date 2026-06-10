"""Phase 3 Provider API 测试。"""

from test_phase1_projects import build_client, create_user


def test_provider_model_key_health_and_usage_metadata() -> None:
    """验证 Provider、模型、key 元数据和 health check。"""

    client = build_client()
    user = create_user(client, "provider-user@example.com")
    headers = {"X-TM-User-Id": user["id"]}

    provider_response = client.post(
        "/api/ai/providers",
        json={"name": "测试 Provider", "slug": "test-provider", "provider_type": "fake"},
    )
    assert provider_response.status_code == 201
    provider = provider_response.json()
    assert provider["status"] == "active"

    list_response = client.get("/api/ai/providers")
    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [provider["id"]]

    model_response = client.post(
        "/api/ai/models",
        json={
            "provider_id": provider["id"],
            "model_name": "fake-model",
            "display_name": "Fake Model",
            "context_window": 128000,
            "max_output_tokens": 4096,
            "supports_streaming": True,
            "is_default": True,
            "is_enabled": True,
        },
    )
    assert model_response.status_code == 201
    model = model_response.json()
    assert model["provider_id"] == provider["id"]

    key_response = client.post(
        f"/api/ai/providers/{provider['id']}/api-keys",
        headers=headers,
        json={"name": "测试 Key", "api_key": "sk-test-secret-value"},
    )
    assert key_response.status_code == 201
    key = key_response.json()
    assert key["masked_key"] == "sk-t...alue"
    assert "sk-test-secret-value" not in key_response.text
    assert "api_key" not in key

    health_response = client.post(f"/api/ai/providers/{provider['id']}/health-check")
    assert health_response.status_code == 200
    health = health_response.json()
    assert health["status"] == "healthy"
    assert health["provider_id"] == provider["id"]
    assert health["payload_json"]["total_tokens"] > 0

    usage_response = client.get("/api/ai/usage", headers=headers)
    assert usage_response.status_code == 200
    assert usage_response.json()["total_tokens"] == 0
