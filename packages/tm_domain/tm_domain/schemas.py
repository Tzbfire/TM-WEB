"""领域层 Pydantic schema。"""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """创建用户请求。"""

    email: str
    display_name: str = Field(min_length=1, max_length=120)


class UserRead(BaseModel):
    """用户响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    status: str


class ProjectCreate(BaseModel):
    """创建项目请求。"""

    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class ProjectRead(BaseModel):
    """项目响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    description: str | None
    status: str
    payload_json: dict[str, Any]


class DesignEntityCreate(BaseModel):
    """创建设计实体请求。"""

    name: str = Field(min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] = Field(default_factory=dict)


class DesignEntityUpdate(BaseModel):
    """更新设计实体请求。"""

    name: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = None
    payload_json: dict[str, Any] | None = None


class DesignEntityRead(BaseModel):
    """设计实体响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    description: str | None
    payload_json: dict[str, Any]


class PromptSyncResult(BaseModel):
    """Prompt 同步结果。"""

    categories: int
    templates: int
    versions: int


class LegacyImportRequest(BaseModel):
    """旧 Storage dry-run 请求。"""

    source_path: str


class LegacyImportReport(BaseModel):
    """旧 Storage dry-run 报告。"""

    source_path: str
    project_count: int
    file_count: int
    recognized_entity_count: int
    skipped_count: int
    errors: list[str]
    actions: list[str]
