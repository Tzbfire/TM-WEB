"""基础 Celery 任务。"""

from tm_worker.celery_app import celery_app


@celery_app.task(name="tm_worker.health.ping")
def ping() -> dict[str, str]:
    """验证 worker 可执行任务。"""

    return {"status": "ok", "service": "worker"}
