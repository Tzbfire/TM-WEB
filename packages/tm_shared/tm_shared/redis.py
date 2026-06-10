"""Redis key 与客户端工具。"""

from redis import Redis

from tm_shared.config import Settings, get_settings


def create_redis_client(settings: Settings | None = None) -> Redis:
    """创建 Redis client。"""

    resolved_settings = settings or get_settings()
    return Redis.from_url(resolved_settings.redis_url, decode_responses=True)


def redis_key(settings: Settings, *parts: object) -> str:
    """按配置前缀拼接 Redis key。"""

    suffix = ":".join(str(part) for part in parts)
    return f"{settings.redis_key_prefix}:{suffix}"


def task_event_stream_key(settings: Settings, job_id: object) -> str:
    """返回任务事件 Redis Stream key。"""

    return redis_key(settings, "tasks", job_id, "events")


def task_cancel_key(settings: Settings, job_id: object) -> str:
    """返回任务取消标记 key。"""

    return redis_key(settings, "tasks", job_id, "cancel")


def agent_event_stream_key(settings: Settings, run_id: object) -> str:
    """返回 Agent 事件 Redis Stream key。"""

    return redis_key(settings, "agent", run_id, "events")


def agent_cancel_key(settings: Settings, run_id: object) -> str:
    """返回 Agent 取消标记 key。"""

    return redis_key(settings, "agent", run_id, "cancel")
