from datetime import UTC, datetime, timedelta

import redis
from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select, text
from sqlalchemy.orm import Session

from src.api.deps import get_db_session
from src.core.config import get_settings
from src.core.metrics import ACTIVE_WORKERS_GAUGE, QUEUE_DEPTH_GAUGE
from src.models.db import AuditResult, Call, ProcessingFailure
from src.models.schemas import SystemHealthResponse
from src.workers.celery_app import celery_app

router = APIRouter(tags=["System Health"])


def _compute_health(db: Session) -> SystemHealthResponse:
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    redis_ok = False
    redis_queue_len = 0
    if not settings.celery_task_always_eager:
        try:
            client = redis.Redis.from_url(
                settings.redis_url, socket_connect_timeout=0.3, socket_timeout=0.3
            )
            redis_ok = bool(client.ping())
            redis_queue_len = int(client.llen("audit_calls") or 0)
        except Exception:
            redis_ok = False

    worker_count = 0
    if redis_ok and not settings.celery_task_always_eager:
        try:
            insp = celery_app.control.inspect(timeout=0.5)
            ping_res = insp.ping() or {}
            worker_count = len(ping_res)
        except Exception:
            worker_count = 0
    elif settings.celery_task_always_eager:
        worker_count = 1

    queued_db = int(
        db.scalar(select(func.count(Call.call_id)).where(Call.status == "QUEUED")) or 0
    )
    processing_db = int(
        db.scalar(select(func.count(Call.call_id)).where(Call.status == "PROCESSING")) or 0
    )
    failed_db = int(
        db.scalar(select(func.count(Call.call_id)).where(Call.status == "FAILED")) or 0
    )
    enqueue_failed_db = int(
        db.scalar(select(func.count(Call.call_id)).where(Call.status == "ENQUEUE_FAILED")) or 0
    )
    total_calls = int(db.scalar(select(func.count(Call.call_id))) or 0)

    queue_depth = max(redis_queue_len, queued_db)
    QUEUE_DEPTH_GAUGE.set(queue_depth)
    ACTIVE_WORKERS_GAUGE.set(worker_count)

    one_min_ago = datetime.now(UTC) - timedelta(minutes=1)
    recent_processed = int(
        db.scalar(
            select(func.count(AuditResult.id)).where(AuditResult.processed_at >= one_min_ago)
        )
        or 0
    )
    error_rate = round((failed_db + enqueue_failed_db) / total_calls, 4) if total_calls else 0.0

    recent_failures_rows = list(
        db.scalars(
            select(ProcessingFailure).order_by(desc(ProcessingFailure.created_at)).limit(10)
        ).all()
    )
    recent_failures = [
        {
            "id": f.id,
            "call_id": f.call_id,
            "stage": f.stage,
            "error_type": f.error_type,
            "error_message": f.error_message,
            "retry_count": f.retry_count,
            "is_terminal": f.is_terminal,
            "created_at": f.created_at.isoformat(),
        }
        for f in recent_failures_rows
    ]

    overall_status = "healthy" if db_ok else "degraded"
    if db_ok and not settings.celery_task_always_eager and not redis_ok:
        overall_status = "degraded"

    return SystemHealthResponse(
        status=overall_status,
        database_ok=db_ok,
        redis_ok=redis_ok,
        queue_depth=queue_depth,
        processing_count=processing_db,
        failed_count=failed_db,
        enqueue_failed_count=enqueue_failed_db,
        error_rate=error_rate,
        throughput_calls_per_min=float(recent_processed),
        worker_count=worker_count,
        ai_provider_mode=settings.ai_provider_mode,
        recent_failures=recent_failures,
    )


@router.get("/health", response_model=SystemHealthResponse)
def liveness_health(db: Session = Depends(get_db_session)) -> SystemHealthResponse:
    return _compute_health(db)


@router.get("/api/v1/system/health", response_model=SystemHealthResponse)
def system_health(db: Session = Depends(get_db_session)) -> SystemHealthResponse:
    return _compute_health(db)
