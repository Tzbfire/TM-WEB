"""Celery 应用入口。"""

from celery import Celery
from tm_shared.config import get_settings

settings = get_settings()

celery_app = Celery(
    "tm_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["tm_worker.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Shanghai",
    enable_utc=True,
    task_track_started=True,
)
