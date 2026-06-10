"""Prompt API。"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from tm_domain.schemas import PromptSyncResult
from tm_prompts.sync import sync_builtin_prompts

from tm_api.deps import provide_db_session

router = APIRouter(prefix="/prompts", tags=["prompts"])


@router.post("/sync-builtins", response_model=PromptSyncResult)
def sync_builtins(
    session: Annotated[Session, Depends(provide_db_session)],
) -> PromptSyncResult:
    """同步内置 Prompt 模板。"""

    return sync_builtin_prompts(session)
