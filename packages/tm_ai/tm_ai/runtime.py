"""AI Provider runtime 抽象。"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class ChatMessage:
    """聊天消息。"""

    role: str
    content: str


@dataclass(frozen=True)
class ChatRequest:
    """聊天请求。"""

    messages: list[ChatMessage]
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ChatChunk:
    """流式聊天片段。"""

    content: str
    is_final: bool = False
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class ChatResult:
    """聊天结果。"""

    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    duration_ms: int
    model: str | None = None
    metadata: dict[str, object] = field(default_factory=dict)


class ProviderAdapter(Protocol):
    """Provider 适配器协议。"""

    provider_type: str

    def chat(self, request: ChatRequest) -> ChatResult:
        """执行一次非流式聊天。"""

    def stream_chat(self, request: ChatRequest) -> Iterator[ChatChunk]:
        """执行一次流式聊天。"""
