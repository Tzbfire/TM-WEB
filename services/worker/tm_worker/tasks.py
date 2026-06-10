"""基础 Celery 任务。"""

import hashlib
import json
import time
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session
from tm_domain.database import create_session_factory
from tm_domain.schemas import TaskEventCreate
from tm_shared.config import Settings, get_settings
from tm_shared.redis import create_redis_client, task_cancel_key, task_event_stream_key

from tm_domain import models, services
from tm_worker.celery_app import celery_app


@celery_app.task(name="tm_worker.health.ping")
def ping() -> dict[str, str]:
    """验证 worker 可执行任务。"""

    return {"status": "ok", "service": "worker"}


def _event_payload(event: models.GenerationEvent) -> dict[str, Any]:
    """转换任务事件为 SSE payload。"""

    return {
        "id": str(event.id),
        "job_id": str(event.job_id),
        "type": event.event_type,
        "event_type": event.event_type,
        "phase": event.phase,
        "percent": event.percent,
        "message": event.message,
        "payload": event.payload_json,
        "payload_json": event.payload_json,
        "created_at": event.created_at.isoformat(),
    }


def _publish_event(settings: Settings, event: models.GenerationEvent) -> None:
    """发布任务事件到 Redis Stream。"""

    client = create_redis_client(settings)
    try:
        client.xadd(
            task_event_stream_key(settings, event.job_id),
            {"payload": json.dumps(_event_payload(event), ensure_ascii=False)},
            maxlen=500,
            approximate=True,
        )
    finally:
        client.close()


def _cancel_requested(settings: Settings, session: Session, job_id: UUID) -> bool:
    """检查任务取消标记。"""

    client = create_redis_client(settings)
    try:
        redis_cancelled = client.get(task_cancel_key(settings, job_id)) == "1"
    finally:
        client.close()
    job = session.get(models.GenerationJob, job_id)
    return bool(redis_cancelled or job and job.payload_json.get("cancel_requested"))


def _record_event(
    settings: Settings,
    session: Session,
    job_id: UUID,
    status: str,
    phase: str,
    percent: int,
    event_type: str,
    message: str,
    payload_json: dict[str, Any] | None = None,
    error_message: str | None = None,
    result_json: dict[str, Any] | None = None,
) -> None:
    """记录任务状态并广播事件。"""

    services.update_task_progress(
        session,
        job_id,
        status=status,
        phase=phase,
        percent=percent,
        error_message=error_message,
        result_json=result_json,
    )
    event = services.append_task_event(
        session,
        job_id,
        TaskEventCreate(
            event_type=event_type,
            phase=phase,
            percent=percent,
            message=message,
            payload_json=payload_json or {},
        ),
    )
    session.commit()
    _publish_event(settings, event)


def _build_generated_payload(job: models.GenerationJob) -> tuple[str, str, dict[str, Any]]:
    """构造确定性生成结果 metadata。"""

    input_json = job.input_json or {}
    source = json.dumps(
        {
            "job_id": str(job.id),
            "project_id": str(job.project_id),
            "job_type": job.job_type,
            "title": job.title,
            "input_json": input_json,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    content_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    storage_key = f"projects/{job.project_id}/generated/{job.id}.md"
    payload_json = {
        "summary": f"{job.title} 已生成",
        "job_type": job.job_type,
        "artifact_type": input_json.get("artifact_type"),
        "storage_key": storage_key,
        "content_hash": content_hash,
        "prompt_template_id": input_json.get("prompt_template_id"),
        "provider_id": input_json.get("provider_id"),
        "model_id": input_json.get("model_id"),
        "usage": {
            "prompt_tokens": len(source),
            "completion_tokens": 128,
            "total_tokens": len(source) + 128,
        },
    }
    return storage_key, content_hash, payload_json


@celery_app.task(name="tm_worker.tasks.run_generation_job")
def run_generation_job(job_id: str) -> dict[str, Any]:
    """执行 Phase 4 生成任务。"""

    settings = get_settings()
    parsed_job_id = UUID(job_id)
    session_factory = create_session_factory(settings)
    session = session_factory()
    current_percent = 0
    try:
        job = session.get(models.GenerationJob, parsed_job_id)
        if job is None:
            raise services.NotFoundError("任务不存在")
        if job.job_type not in services.GENERATE_JOB_TYPES.values():
            raise services.ConflictError("生成任务类型无效")
        input_json = job.input_json or {}
        step_delay_seconds = max(0.0, float(input_json.get("step_delay_seconds", 0.0)))
        steps = [
            ("preparing", 10, "准备生成上下文"),
            ("thinking", 30, "读取项目设定与 Prompt"),
            ("drafting", 60, "生成结果草案"),
            ("validating", 80, "校验生成 metadata"),
            ("persisting", 95, "保存生成结果 metadata"),
        ]

        for phase, percent, message in steps:
            current_percent = percent
            if _cancel_requested(settings, session, parsed_job_id):
                _record_event(
                    settings,
                    session,
                    parsed_job_id,
                    status="cancelled",
                    phase="cancelled",
                    percent=percent,
                    event_type="warning",
                    message="任务已取消",
                )
                return {"status": "cancelled", "job_id": job_id}
            _record_event(
                settings,
                session,
                parsed_job_id,
                status="running",
                phase=phase,
                percent=percent,
                event_type="thinking" if phase == "thinking" else "progress",
                message=message,
            )
            if step_delay_seconds:
                time.sleep(step_delay_seconds)

        storage_key, content_hash, payload_json = _build_generated_payload(job)
        artifact = services.create_generated_result_for_job(
            session,
            job,
            storage_key=storage_key,
            content_hash=content_hash,
            payload_json=payload_json,
        )
        result_json = {
            "artifact_id": str(artifact.id),
            "artifact_type": input_json.get("artifact_type"),
            "storage_key": storage_key,
            "content_hash": content_hash,
            "summary": payload_json["summary"],
            "usage": payload_json["usage"],
        }
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="succeeded",
            phase="done",
            percent=100,
            event_type="done",
            message="生成任务已完成",
            result_json=result_json,
            payload_json={"result": result_json},
        )
        return {"status": "succeeded", "job_id": job_id, "artifact_id": str(artifact.id)}
    except Exception as exc:
        session.rollback()
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="failed",
            phase="failed",
            percent=current_percent,
            event_type="error",
            message=str(exc),
            error_message=str(exc),
        )
        return {"status": "failed", "job_id": job_id, "error": str(exc)}
    finally:
        session.close()


@celery_app.task(name="tm_worker.tasks.run_index_rebuild_job")
def run_index_rebuild_job(job_id: str) -> dict[str, Any]:
    """执行 Phase 5 索引重建任务。"""

    settings = get_settings()
    parsed_job_id = UUID(job_id)
    session_factory = create_session_factory(settings)
    session = session_factory()
    current_percent = 0
    try:
        job = session.get(models.GenerationJob, parsed_job_id)
        if job is None:
            raise services.NotFoundError("任务不存在")
        if job.job_type != services.REBUILD_INDEX_JOB_TYPE:
            raise services.ConflictError("索引任务类型无效")
        steps = [
            ("preparing", 10, "准备索引重建"),
            ("thinking", 30, "分析章节 metadata"),
            ("validating", 60, "校验索引来源"),
            ("persisting", 90, "写入索引 metadata"),
        ]
        for phase, percent, message in steps:
            current_percent = percent
            if _cancel_requested(settings, session, parsed_job_id):
                _record_event(
                    settings,
                    session,
                    parsed_job_id,
                    status="cancelled",
                    phase="cancelled",
                    percent=percent,
                    event_type="warning",
                    message="任务已取消",
                )
                return {"status": "cancelled", "job_id": job_id}
            _record_event(
                settings,
                session,
                parsed_job_id,
                status="running",
                phase=phase,
                percent=percent,
                event_type="thinking" if phase == "thinking" else "progress",
                message=message,
            )
        result_json = services.rebuild_project_index(session, job)
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="succeeded",
            phase="done",
            percent=100,
            event_type="done",
            message="索引重建已完成",
            result_json=result_json,
            payload_json={"result": result_json},
        )
        return {"status": "succeeded", "job_id": job_id, **result_json}
    except Exception as exc:
        session.rollback()
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="failed",
            phase="failed",
            percent=current_percent,
            event_type="error",
            message=str(exc),
            error_message=str(exc),
        )
        return {"status": "failed", "job_id": job_id, "error": str(exc)}
    finally:
        session.close()


@celery_app.task(name="tm_worker.tasks.run_demo_generation_job")
def run_demo_generation_job(job_id: str) -> dict[str, Any]:
    """执行 demo 生成任务。"""

    settings = get_settings()
    parsed_job_id = UUID(job_id)
    session_factory = create_session_factory(settings)
    session = session_factory()
    current_percent = 0
    try:
        job = session.get(models.GenerationJob, parsed_job_id)
        if job is None:
            raise services.NotFoundError("任务不存在")
        input_json = job.input_json or {}
        step_delay_seconds = max(0.0, float(input_json.get("step_delay_seconds", 0.2)))
        fail_at_phase = input_json.get("fail_at_phase")
        steps = [
            ("preparing", 5, "准备生成上下文"),
            ("thinking", 20, "分析项目设定"),
            ("drafting", 45, "生成示例草稿"),
            ("validating", 70, "校验生成结果"),
            ("persisting", 90, "保存生成结果"),
        ]

        for phase, percent, message in steps:
            current_percent = percent
            if _cancel_requested(settings, session, parsed_job_id):
                _record_event(
                    settings,
                    session,
                    parsed_job_id,
                    status="cancelled",
                    phase="cancelled",
                    percent=percent,
                    event_type="warning",
                    message="任务已取消",
                )
                return {"status": "cancelled", "job_id": job_id}
            if fail_at_phase == phase:
                raise RuntimeError(f"模拟任务在 {phase} 阶段失败")
            _record_event(
                settings,
                session,
                parsed_job_id,
                status="running",
                phase=phase,
                percent=percent,
                event_type="thinking" if phase == "thinking" else "progress",
                message=message,
            )
            if step_delay_seconds:
                time.sleep(step_delay_seconds)

        result_json = {
            "summary": "Demo 生成任务已完成",
            "items": ["世界观摘要", "角色动机", "剧情钩子"],
        }
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="succeeded",
            phase="done",
            percent=100,
            event_type="done",
            message="任务已完成",
            result_json=result_json,
            payload_json={"result": result_json},
        )
        return {"status": "succeeded", "job_id": job_id}
    except Exception as exc:
        session.rollback()
        _record_event(
            settings,
            session,
            parsed_job_id,
            status="failed",
            phase="failed",
            percent=current_percent,
            event_type="error",
            message=str(exc),
            error_message=str(exc),
        )
        return {"status": "failed", "job_id": job_id, "error": str(exc)}
    finally:
        session.close()
