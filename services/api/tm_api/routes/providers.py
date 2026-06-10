"""AI Provider API。"""

from fastapi import APIRouter

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("")
def list_providers() -> list[dict[str, str]]:
    """返回首版 Provider 元数据占位列表。"""

    return []
