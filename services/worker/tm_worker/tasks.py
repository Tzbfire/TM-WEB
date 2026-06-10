"""基础 Celery 任务。"""

import hashlib
import json
import time
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session
from tm_domain.database import create_session_factory
from tm_domain.schemas import AgentEventCreate, TaskEventCreate
from tm_shared.config import Settings, get_settings
from tm_shared.redis import (
    agent_cancel_key,
    agent_event_stream_key,
    create_redis_client,
    task_cancel_key,
    task_event_stream_key,
)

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


def _agent_event_payload(event: models.AgentEvent) -> dict[str, Any]:
    """转换 Agent 事件为 SSE payload。"""

    return {
        "id": str(event.id),
        "run_id": str(event.run_id),
        "type": event.event_type,
        "event_type": event.event_type,
        "phase": event.phase,
        "percent": event.percent,
        "message": event.message,
        "payload": event.payload_json,
        "payload_json": event.payload_json,
        "created_at": event.created_at.isoformat(),
    }


def _publish_agent_event(settings: Settings, event: models.AgentEvent) -> None:
    """发布 Agent 事件到 Redis Stream。"""

    client = create_redis_client(settings)
    try:
        client.xadd(
            agent_event_stream_key(settings, event.run_id),
            {"payload": json.dumps(_agent_event_payload(event), ensure_ascii=False)},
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


def _agent_cancel_requested(settings: Settings, session: Session, run_id: UUID) -> bool:
    """检查 Agent run 取消标记。"""

    client = create_redis_client(settings)
    try:
        redis_cancelled = client.get(agent_cancel_key(settings, run_id)) == "1"
    finally:
        client.close()
    run = session.get(models.AgentRun, run_id)
    return bool(redis_cancelled or run and run.payload_json.get("cancel_requested"))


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


def _record_agent_event(
    settings: Settings,
    session: Session,
    run_id: UUID,
    status: str,
    phase: str,
    percent: int,
    event_type: str,
    message: str,
    payload_json: dict[str, Any] | None = None,
    error_message: str | None = None,
    result_json: dict[str, Any] | None = None,
) -> None:
    """记录 Agent 状态并广播事件。"""

    services.update_agent_run_progress(
        session,
        run_id,
        status=status,
        phase=phase,
        percent=percent,
        error_message=error_message,
        result_json=result_json,
    )
    event = services.append_agent_event(
        session,
        run_id,
        AgentEventCreate(
            event_type=event_type,
            phase=phase,
            percent=percent,
            message=message,
            payload_json=payload_json or {},
        ),
    )
    session.commit()
    _publish_agent_event(settings, event)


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


def _build_chapter_body_payload(
    job: models.GenerationJob,
    chapter: models.GeneratedChapter,
    rewrite_type: str | None = None,
) -> tuple[str, str, dict[str, Any], list[str]]:
    """构造确定性章节正文 metadata 与流式 chunk。"""

    input_json = job.input_json or {}
    operation = "rewrite" if rewrite_type else "generate"
    source = json.dumps(
        {
            "job_id": str(job.id),
            "project_id": str(job.project_id),
            "chapter_id": str(chapter.id),
            "chapter_title": chapter.title,
            "chapter_index": chapter.chapter_index,
            "operation": operation,
            "rewrite_type": rewrite_type,
            "input_json": input_json,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    paragraphs = [
        f"# {chapter.title}",
        f"第 {chapter.chapter_index} 章正文由 Phase 6 章节生产链路生成。",
        "本段模拟 WriterPlugin.GenerateChapter 的流式正文输出，并保留对象存储 metadata。",
        "人物、世界规则、章节规划和上下文包会在真实 Provider 接入后进入 Prompt。",
    ]
    if rewrite_type:
        paragraphs.append(f"AutoRewrite 已按 {rewrite_type} 策略生成改写版本。")
    if input_json.get("auto_rewrite"):
        paragraphs.append("生成后自动改写已启用，当前版本包含 polish metadata。")
    content = "\n\n".join(paragraphs)
    content_hash = hashlib.sha256(f"{source}\n{content}".encode()).hexdigest()
    suffix = "rewrite" if rewrite_type else "body"
    storage_key = f"projects/{job.project_id}/chapters/{chapter.id}/{job.id}-{suffix}.md"
    chunks = [paragraph for paragraph in paragraphs if paragraph]
    usage = {
        "prompt_tokens": len(source),
        "completion_tokens": len(content),
        "total_tokens": len(source) + len(content),
        "duration_ms": 0,
    }
    payload_json = {
        "summary": f"{chapter.title} 正文{'改写' if rewrite_type else '生成'}完成",
        "job_type": job.job_type,
        "operation": operation,
        "rewrite_type": rewrite_type,
        "storage_key": storage_key,
        "content_hash": content_hash,
        "preview": content[:240],
        "chunk_count": len(chunks),
        "source_version_id": input_json.get("source_version_id"),
        "source_version_number": input_json.get("source_version_number"),
        "prompt_template_id": input_json.get("prompt_template_id"),
        "provider_id": input_json.get("provider_id"),
        "model_id": input_json.get("model_id"),
        "usage": usage,
        "diff": {
            "changed": bool(rewrite_type),
            "summary": "首版记录确定性 diff metadata，后续接入真实正文 diff。",
        },
    }
    return storage_key, content_hash, payload_json, chunks

def _run_chapter_job(
    settings: Settings,
    session: Session,
    job: models.GenerationJob,
) -> dict[str, Any]:
    """执行章节正文生成或 AutoRewrite 任务。"""

    parsed_job_id = job.id
    job_id = str(job.id)
    current_percent = 0
    input_json = job.input_json or {}
    chapter_id = input_json.get("chapter_id")
    if chapter_id is None:
        raise services.ConflictError("章节任务缺少 chapter_id")
    chapter = session.get(models.GeneratedChapter, UUID(str(chapter_id)))
    if chapter is None or chapter.project_id != job.project_id:
        raise services.NotFoundError("章节不存在")
    rewrite_type = (
        input_json.get("rewrite_type")
        if job.job_type == services.CHAPTER_REWRITE_JOB_TYPE
        else None
    )
    steps = [
        ("preparing", 10, "准备章节上下文"),
        ("thinking", 25, "构造章节 Prompt metadata"),
        ("drafting", 50, "流式生成章节正文"),
        ("validating", 75, "校验章节正文 metadata"),
        ("rewriting" if rewrite_type else "polishing", 88, "处理 AutoRewrite metadata"),
        ("persisting", 95, "保存章节版本 metadata"),
    ]
    storage_key = ""
    content_hash = ""
    payload_json: dict[str, Any] = {}
    chunks: list[str] = []
    try:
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
            if phase == "drafting":
                storage_key, content_hash, payload_json, chunks = _build_chapter_body_payload(
                    job, chapter, str(rewrite_type) if rewrite_type else None
                )
                for index, chunk in enumerate(chunks, start=1):
                    _record_event(
                        settings,
                        session,
                        parsed_job_id,
                        status="running",
                        phase="drafting",
                        percent=min(74, 50 + index * 4),
                        event_type="chunk",
                        message=f"章节正文 chunk {index}",
                        payload_json={
                            "chunk_index": index,
                            "delta": chunk,
                            "storage_key": storage_key,
                        },
                    )
        services.record_chapter_generation_validation(
            session,
            job.project_id,
            chapter.id,
            check_type="chapter_body",
            result_status="passed",
            severity="info",
            message="章节正文 metadata 校验通过",
            payload_json={"content_hash": content_hash, "chunk_count": len(chunks)},
        )
        version = services.append_chapter_version_for_job(
            session,
            job,
            storage_key=storage_key,
            content_hash=content_hash,
            payload_json=payload_json,
        )
        services.record_usage_for_chapter_job(session, job, payload_json)
        result_json = {
            "chapter_id": str(chapter.id),
            "version_id": str(version.id),
            "version_number": version.version_number,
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
            message="章节任务已完成",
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


@celery_app.task(name="tm_worker.tasks.run_generation_job")
def run_generation_job(job_id: str) -> dict[str, Any]:
    """执行生成任务。"""

    settings = get_settings()
    parsed_job_id = UUID(job_id)
    session_factory = create_session_factory(settings)
    session = session_factory()
    current_percent = 0
    try:
        job = session.get(models.GenerationJob, parsed_job_id)
        if job is None:
            raise services.NotFoundError("任务不存在")
        if job.job_type in services.CHAPTER_JOB_TYPES:
            return _run_chapter_job(settings, session, job)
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


@celery_app.task(name="tm_worker.tasks.run_agent_runtime_job")
def run_agent_runtime_job(run_id: str) -> dict[str, Any]:
    """执行 Phase 7 Agent runtime 首版任务。"""

    settings = get_settings()
    parsed_run_id = UUID(run_id)
    session_factory = create_session_factory(settings)
    session = session_factory()
    current_percent = 0
    try:
        run = session.get(models.AgentRun, parsed_run_id)
        if run is None:
            raise services.NotFoundError("Agent run 不存在")
        if run.status in services.AGENT_TERMINAL_STATUSES:
            return {"status": run.status, "run_id": run_id}
        if _agent_cancel_requested(settings, session, parsed_run_id):
            _record_agent_event(
                settings,
                session,
                parsed_run_id,
                status="cancelled",
                phase="cancelled",
                percent=run.percent,
                event_type="warning",
                message="Agent run 已取消",
            )
            return {"status": "cancelled", "run_id": run_id}
        _record_agent_event(
            settings,
            session,
            parsed_run_id,
            status="running",
            phase="preparing",
            percent=10,
            event_type="thinking",
            message="准备 Agent runtime",
        )
        current_percent = 10
        run = services.run_agent_read_cycle(session, parsed_run_id)
        session.commit()
        for event in services.list_agent_events_for_user(session, run.user_id, parsed_run_id):
            _publish_agent_event(settings, event)
        return {"status": run.status, "run_id": run_id}
    except Exception as exc:
        session.rollback()
        _record_agent_event(
            settings,
            session,
            parsed_run_id,
            status="failed",
            phase="failed",
            percent=current_percent,
            event_type="error",
            message=str(exc),
            error_message=str(exc),
        )
        return {"status": "failed", "run_id": run_id, "error": str(exc)}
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
