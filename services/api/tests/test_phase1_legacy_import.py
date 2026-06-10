"""Phase 1 旧 Storage dry-run 测试。"""

from pathlib import Path

from test_phase1_projects import build_client


def test_legacy_storage_dry_run_does_not_modify_source(tmp_path: Path) -> None:
    client = build_client()
    project_dir = tmp_path / "Projects" / "Demo"
    project_dir.mkdir(parents=True)
    entity_file = project_dir / "characters.json"
    skipped_file = project_dir / "image.png"
    entity_file.write_text("{}", encoding="utf-8")
    skipped_file.write_bytes(b"png")
    before = {path: path.stat().st_mtime_ns for path in (entity_file, skipped_file, project_dir)}

    response = client.post(
        "/api/imports/legacy-storage/dry-run",
        json={"source_path": str(tmp_path / "Projects")},
    )

    after = {path: path.stat().st_mtime_ns for path in (entity_file, skipped_file, project_dir)}
    assert response.status_code == 200
    assert response.json()["project_count"] == 1
    assert response.json()["file_count"] == 2
    assert response.json()["recognized_entity_count"] == 1
    assert response.json()["skipped_count"] == 1
    assert before == after
