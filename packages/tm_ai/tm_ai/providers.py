"""AI Provider 适配器。"""

from collections.abc import Iterator

from tm_ai.runtime import ChatChunk, ChatRequest, ChatResult


class FakeProviderAdapter:
    """确定性测试 Provider。"""

    provider_type = "fake"

    def chat(self, request: ChatRequest) -> ChatResult:
        """返回确定性测试内容。"""

        prompt = "\n".join(message.content for message in request.messages)
        content = f"[fake:{request.model or 'default'}] 已接收 Prompt：{prompt[:120]}"
        prompt_tokens = max(1, len(prompt) // 4)
        completion_tokens = max(1, len(content) // 4)
        return ChatResult(
            content=content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            duration_ms=12,
            model=request.model,
            metadata={"provider": "fake"},
        )

    def stream_chat(self, request: ChatRequest) -> Iterator[ChatChunk]:
        """返回固定流式片段。"""

        result = self.chat(request)
        for part in (result.content[:24], result.content[24:]):
            if part:
                yield ChatChunk(content=part)
        yield ChatChunk(content="", is_final=True, metadata={"total_tokens": result.total_tokens})


class ClaudeProviderAdapter:
    """Claude Provider 适配器占位实现。"""

    provider_type = "claude"

    def __init__(self, api_key: str | None = None) -> None:
        """初始化 Claude 适配器。"""

        self.api_key = api_key
        self._fake = FakeProviderAdapter()

    def chat(self, request: ChatRequest) -> ChatResult:
        """按 Claude Messages API 语义执行聊天。"""

        if not self.api_key:
            return self._fake.chat(request)
        raise NotImplementedError("真实 Claude 调用将在接入外部 SDK 后启用")

    def stream_chat(self, request: ChatRequest) -> Iterator[ChatChunk]:
        """按 Claude streaming 语义输出片段。"""

        if not self.api_key:
            yield from self._fake.stream_chat(request)
            return
        raise NotImplementedError("真实 Claude streaming 将在接入外部 SDK 后启用")


class OpenAICompatibleProviderAdapter:
    """OpenAI-compatible Provider 适配器占位实现。"""

    provider_type = "openai-compatible"

    def __init__(self, base_url: str | None = None, api_key: str | None = None) -> None:
        """初始化 OpenAI-compatible 适配器。"""

        self.base_url = base_url
        self.api_key = api_key
        self._fake = FakeProviderAdapter()

    def chat(self, request: ChatRequest) -> ChatResult:
        """执行 OpenAI-compatible 聊天。"""

        if not self.api_key:
            return self._fake.chat(request)
        raise NotImplementedError("真实 OpenAI-compatible 调用将在接入 HTTP client 后启用")

    def stream_chat(self, request: ChatRequest) -> Iterator[ChatChunk]:
        """执行 OpenAI-compatible streaming。"""

        if not self.api_key:
            yield from self._fake.stream_chat(request)
            return
        raise NotImplementedError("真实 OpenAI-compatible streaming 将在接入 HTTP client 后启用")


def build_adapter(
    provider_type: str,
    base_url: str | None = None,
    api_key: str | None = None,
) -> FakeProviderAdapter | ClaudeProviderAdapter | OpenAICompatibleProviderAdapter:
    """按 Provider 类型构建适配器。"""

    if provider_type == "claude":
        return ClaudeProviderAdapter(api_key=api_key)
    if provider_type == "openai-compatible":
        return OpenAICompatibleProviderAdapter(base_url=base_url, api_key=api_key)
    return FakeProviderAdapter()
