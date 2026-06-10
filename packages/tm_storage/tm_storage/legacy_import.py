"""旧 Storage dry-run 扫描。"""

from pathlib import Path

from tm_domain.schemas import LegacyImportReport

RECOGNIZED_SUFFIXES = {".json", ".txt", ".md"}
RECOGNIZED_ENTITY_HINTS = {
    "world",
    "rule",
    "character",
    "faction",
    "location",
    "plot",
    "material",
    "chapter",
    "outline",
}


def dry_run_legacy_import(source_path: str) -> LegacyImportReport:
    """只读扫描旧 Storage 目录并返回导入报告。"""

    root = Path(source_path).expanduser().resolve()
    errors: list[str] = []
    actions: list[str] = []

    if not root.exists():
        return LegacyImportReport(
            source_path=str(root),
            project_count=0,
            file_count=0,
            recognized_entity_count=0,
            skipped_count=0,
            errors=["源目录不存在"],
            actions=[],
        )
    if not root.is_dir():
        return LegacyImportReport(
            source_path=str(root),
            project_count=0,
            file_count=0,
            recognized_entity_count=0,
            skipped_count=0,
            errors=["源路径不是目录"],
            actions=[],
        )

    project_dirs = [path for path in root.iterdir() if path.is_dir()]
    if not project_dirs:
        project_dirs = [root]

    file_count = 0
    recognized_entity_count = 0
    skipped_count = 0

    for project_dir in project_dirs:
        actions.append(f"准备导入项目：{project_dir.name}")
        for path in project_dir.rglob("*"):
            if path.is_dir():
                continue
            file_count += 1
            if path.suffix.lower() not in RECOGNIZED_SUFFIXES:
                skipped_count += 1
                continue
            normalized = path.as_posix().lower()
            if any(hint in normalized for hint in RECOGNIZED_ENTITY_HINTS):
                recognized_entity_count += 1
                actions.append(f"识别实体文件：{path.relative_to(project_dir)}")
            else:
                skipped_count += 1

    return LegacyImportReport(
        source_path=str(root),
        project_count=len(project_dirs),
        file_count=file_count,
        recognized_entity_count=recognized_entity_count,
        skipped_count=skipped_count,
        errors=errors,
        actions=actions,
    )
