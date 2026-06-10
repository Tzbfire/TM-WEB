"""旧 Storage 导入 API。"""

from fastapi import APIRouter
from tm_domain.schemas import LegacyImportReport, LegacyImportRequest
from tm_storage.legacy_import import dry_run_legacy_import

router = APIRouter(prefix="/imports", tags=["imports"])


@router.post("/legacy-storage/dry-run", response_model=LegacyImportReport)
def dry_run_legacy_storage(data: LegacyImportRequest) -> LegacyImportReport:
    """只读扫描旧 Storage 目录。"""

    return dry_run_legacy_import(data.source_path)
