"""AI 用量辅助函数。"""

from tm_ai.runtime import ChatResult


def usage_payload(result: ChatResult) -> dict[str, object]:
    """转换 runtime 结果为 usage metadata。"""

    return {
        "model": result.model,
        "metadata": result.metadata,
    }
