"""AI key 安全辅助函数。"""

from hashlib import sha256


def fingerprint_key(api_key: str) -> str:
    """生成 API key 指纹。"""

    return sha256(api_key.encode("utf-8")).hexdigest()


def mask_key(api_key: str) -> str:
    """生成前端可展示的脱敏 key。"""

    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"


def build_secret_ref(fingerprint: str) -> str:
    """生成本地开发用 secret 引用。"""

    return f"local-dev://ai-api-keys/{fingerprint[:16]}"
