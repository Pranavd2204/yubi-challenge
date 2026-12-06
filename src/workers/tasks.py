from src.core.config import get_settings
from src.core.logging import get_logger
from src.core.metrics import AUDIT_FAILURES_TOTAL
from src.persistence.database import session_scope
from src.persistence.repositories import CallRepository
from src.workers.celery_app import celery_app
from src.workers.pipeline import run_audit_pipeline

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="yubi.audit_call",
    max_retries=3,
    default_retry_delay=2,
)
def audit_call_task(self, call_id: str) -> dict:
    """Asynchronous Celery task executing the safety audit pipeline with failure recording."""
    retry_count = int(getattr(self.request, "retries", 0))
    max_retries = int(getattr(self, "max_retries", 3))

    with session_scope() as db:
        try:
            result = run_audit_pipeline(db, call_id, actor="celery_worker")
            return {
                "call_id": call_id,
                "audit_id": result.id,
                "audit_status": result.audit_status,
            }
        except LookupError as exc:
            AUDIT_FAILURES_TOTAL.labels(stage="worker_lookup").inc()
            CallRepository(db).record_processing_failure(
                call_id=call_id,
                stage="worker_lookup",
                error_type=type(exc).__name__,
                error_message=str(exc),
                retry_count=retry_count,
                is_terminal=True,
            )
            raise
        except Exception as exc:
            is_terminal = retry_count >= max_retries
            AUDIT_FAILURES_TOTAL.labels(stage="audit_pipeline").inc()
            logger.error(
                "Audit task failed",
                extra={
                    "call_id": call_id,
                    "retry_count": retry_count,
                    "is_terminal": is_terminal,
                    "error": str(exc),
                },
            )
            CallRepository(db).record_processing_failure(
                call_id=call_id,
                stage="audit_pipeline",
                error_type=type(exc).__name__,
                error_message=str(exc),
                retry_count=retry_count,
                is_terminal=is_terminal,
            )
            if not is_terminal:
                countdown = min(2 ** (retry_count + 1), 30)
                raise self.retry(exc=exc, countdown=countdown) from exc
            return {
                "call_id": call_id,
                "audit_status": "FAILED",
                "error": str(exc),
            }


def dispatch_audit_task(call_id: str) -> str:
    """
    Dispatch call_id to Celery/Redis queue.
    If eager mode is enabled, executes synchronously inside the task runner.
    Raises if broker enqueue fails so caller/API records ENQUEUE_FAILED (Invariant 1).
    """
    settings = get_settings()
    if settings.celery_task_always_eager:
        celery_app.conf.task_always_eager = True
        res = audit_call_task.apply(args=[call_id])
        return str(res.id)

    async_res = audit_call_task.apply_async(args=[call_id], queue="audit_calls")
    return str(async_res.id)
