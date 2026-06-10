"""Phase 1 Prompt 同步测试。"""

from test_phase1_projects import build_client


def test_prompt_builtin_sync_is_idempotent() -> None:
    client = build_client()

    first_response = client.post("/api/prompts/sync-builtins")
    second_response = client.post("/api/prompts/sync-builtins")

    assert first_response.status_code == 200
    assert first_response.json() == {"categories": 3, "templates": 15, "versions": 15, "skills": 3}
    assert second_response.status_code == 200
    assert second_response.json() == {"categories": 0, "templates": 0, "versions": 0, "skills": 0}
