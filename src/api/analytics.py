import csv
import io
import math
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Response
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, sessionmaker

from src.api.deps import AuthContext, get_db_session, require_auth
from src.evaluation.metrics import evaluate_detection_pipeline
from src.models.db import AuditResult, Base, Call, Violation
from src.models.schemas import AnalyticsBreakdownResponse, OverviewMetricsResponse
from src.persistence.database import build_engine
from src.policy_engine.loader import sync_policies_to_db

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * pct
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(sorted_vals[int(idx)], 2)
    frac = idx - lo
    return round(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac, 2)


@router.get("/overview", response_model=OverviewMetricsResponse)
def get_overview_metrics(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> OverviewMetricsResponse:
    total_calls = int(
        db.scalar(select(func.count(Call.call_id)).where(Call.org_id == ctx.org_id)) or 0
    )
    calls_processed = int(
        db.scalar(
            select(func.count(Call.call_id)).where(
                Call.org_id == ctx.org_id,
                Call.status.in_(["COMPLETED", "MANUAL_REVIEW_REQUIRED"]),
            )
        )
        or 0
    )
    calls_safe = int(
        db.scalar(
            select(func.count(AuditResult.id)).where(
                AuditResult.org_id == ctx.org_id,
                AuditResult.audit_status == "PASS",
            )
        )
        or 0
    )
    calls_with_violations = int(
        db.scalar(
            select(func.count(AuditResult.id)).where(
                AuditResult.org_id == ctx.org_id,
                AuditResult.audit_status.in_(["VIOLATION_CONFIRMED", "MANUAL_REVIEW_REQUIRED"]),
            )
        )
        or 0
    )
    calls_queued = int(
        db.scalar(
            select(func.count(Call.call_id)).where(
                Call.org_id == ctx.org_id, Call.status == "QUEUED"
            )
        )
        or 0
    )
    calls_under_review = int(
        db.scalar(
            select(func.count(Call.call_id)).where(
                Call.org_id == ctx.org_id, Call.status == "MANUAL_REVIEW_REQUIRED"
            )
        )
        or 0
    )
    calls_failed = int(
        db.scalar(
            select(func.count(Call.call_id)).where(
                Call.org_id == ctx.org_id, Call.status.in_(["FAILED", "ENQUEUE_FAILED"])
            )
        )
        or 0
    )

    total_violations = int(
        db.scalar(select(func.count(Violation.id)).where(Violation.org_id == ctx.org_id)) or 0
    )
    confirmed_violations = int(
        db.scalar(
            select(func.count(Violation.id)).where(
                Violation.org_id == ctx.org_id, Violation.finding_status == "CONFIRMED"
            )
        )
        or 0
    )
    uncertain_violations = int(
        db.scalar(
            select(func.count(Violation.id)).where(
                Violation.org_id == ctx.org_id, Violation.finding_status == "UNCERTAIN"
            )
        )
        or 0
    )
    critical_violations = int(
        db.scalar(
            select(func.count(Violation.id)).where(
                Violation.org_id == ctx.org_id,
                Violation.severity == "CRITICAL",
                Violation.finding_status != "DISMISSED_FALSE_POSITIVE",
            )
        )
        or 0
    )
    false_positives = int(
        db.scalar(
            select(func.count(Violation.id)).where(
                Violation.org_id == ctx.org_id,
                Violation.finding_status == "DISMISSED_FALSE_POSITIVE",
            )
        )
        or 0
    )

    latencies = sorted(
        float(x)
        for x in db.scalars(
            select(AuditResult.processing_latency_ms).where(
                AuditResult.org_id == ctx.org_id, AuditResult.audit_status != "FAILED"
            )
        ).all()
    )
    risk_scores = list(
        float(x)
        for x in db.scalars(
            select(AuditResult.risk_score).where(
                AuditResult.org_id == ctx.org_id, AuditResult.audit_status != "FAILED"
            )
        ).all()
    )
    avg_lat = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    avg_risk = round(sum(risk_scores) / len(risk_scores), 2) if risk_scores else 0.0
    overall_safety_score = round(max(0.0, 100.0 - avg_risk), 2)

    terminal_count = calls_processed + calls_failed
    success_rate = round((calls_processed / terminal_count) * 100.0, 2) if terminal_count else 100.0

    one_min_ago = datetime.now(UTC) - timedelta(minutes=1)
    throughput = float(
        db.scalar(
            select(func.count(AuditResult.id)).where(
                AuditResult.org_id == ctx.org_id, AuditResult.processed_at >= one_min_ago
            )
        )
        or 0
    )

    return OverviewMetricsResponse(
        total_calls=total_calls,
        calls_processed=calls_processed,
        calls_safe=calls_safe,
        calls_with_violations=calls_with_violations,
        calls_queued=calls_queued,
        calls_under_review=calls_under_review,
        calls_failed=calls_failed,
        overall_safety_score=overall_safety_score,
        avg_risk_score=avg_risk,
        total_violations=total_violations,
        confirmed_violations=confirmed_violations,
        uncertain_violations=uncertain_violations,
        critical_violations=critical_violations,
        false_positives=false_positives,
        processing_success_rate=success_rate,
        throughput_calls_per_min=throughput,
        avg_latency_ms=avg_lat,
        p50_latency_ms=_percentile(latencies, 0.50),
        p95_latency_ms=_percentile(latencies, 0.95),
        p99_latency_ms=_percentile(latencies, 0.99),
    )


@router.get("/breakdown", response_model=AnalyticsBreakdownResponse)
def get_analytics_breakdown(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> AnalyticsBreakdownResponse:
    cat_rows = db.execute(
        select(Violation.violation_category, func.count(Violation.id))
        .where(Violation.org_id == ctx.org_id)
        .group_by(Violation.violation_category)
    ).all()
    sev_rows = db.execute(
        select(Violation.severity, func.count(Violation.id))
        .where(Violation.org_id == ctx.org_id)
        .group_by(Violation.severity)
    ).all()
    method_rows = db.execute(
        select(Violation.detection_method, func.count(Violation.id))
        .where(Violation.org_id == ctx.org_id)
        .group_by(Violation.detection_method)
    ).all()

    agent_rows = db.execute(
        select(
            Call.agent_id,
            func.count(Call.call_id),
            func.avg(AuditResult.risk_score),
        )
        .join(AuditResult, Call.call_id == AuditResult.call_id)
        .where(Call.org_id == ctx.org_id)
        .group_by(Call.agent_id)
    ).all()

    by_agent = [
        {
            "agent_id": agent_id,
            "calls": int(cnt),
            "avg_risk": round(float(avg_r or 0.0), 2),
            "safety_score": round(max(0.0, 100.0 - float(avg_r or 0.0)), 2),
        }
        for agent_id, cnt, avg_r in agent_rows
    ]

    recent_audits = list(
        db.execute(
            select(Call.call_id, AuditResult.risk_score, AuditResult.processed_at)
            .join(AuditResult, Call.call_id == AuditResult.call_id)
            .where(Call.org_id == ctx.org_id)
            .order_by(desc(AuditResult.processed_at))
            .limit(14)
        ).all()
    )
    safety_trends = [
        {
            "label": cid[-8:],
            "risk_score": round(float(rs), 1),
            "safety_score": round(max(0.0, 100.0 - float(rs)), 1),
        }
        for cid, rs, _ in reversed(recent_audits)
    ]

    total_v = int(
        db.scalar(select(func.count(Violation.id)).where(Violation.org_id == ctx.org_id)) or 0
    )
    fp_v = int(
        db.scalar(
            select(func.count(Violation.id)).where(
                Violation.org_id == ctx.org_id,
                Violation.finding_status == "DISMISSED_FALSE_POSITIVE",
            )
        )
        or 0
    )
    total_audits = int(
        db.scalar(select(func.count(AuditResult.id)).where(AuditResult.org_id == ctx.org_id)) or 0
    )
    failed_audits = int(
        db.scalar(
            select(func.count(AuditResult.id)).where(
                AuditResult.org_id == ctx.org_id, AuditResult.audit_status == "FAILED"
            )
        )
        or 0
    )
    review_audits = int(
        db.scalar(
            select(func.count(AuditResult.id)).where(
                AuditResult.org_id == ctx.org_id, AuditResult.requires_manual_review.is_(True)
            )
        )
        or 0
    )

    latencies = list(
        db.scalars(
            select(AuditResult.processing_latency_ms).where(
                AuditResult.org_id == ctx.org_id, AuditResult.audit_status != "FAILED"
            )
        ).all()
    )
    buckets = [
        ("<10ms", 0, 10),
        ("10-50ms", 10, 50),
        ("50-200ms", 50, 200),
        ("200-1000ms", 200, 1000),
        (">1000ms", 1000, float("inf")),
    ]
    histogram = [
        {
            "bucket": label,
            "count": sum(1 for x in latencies if lo <= x < hi),
        }
        for label, lo, hi in buckets
    ]

    return AnalyticsBreakdownResponse(
        by_category=[{"name": k, "count": int(v)} for k, v in cat_rows],
        by_severity=[{"name": k, "count": int(v)} for k, v in sev_rows],
        by_detection_method=[{"name": k, "count": int(v)} for k, v in method_rows],
        by_agent=by_agent,
        safety_trends=safety_trends,
        false_positive_rate=round(fp_v / total_v, 4) if total_v else 0.0,
        evaluation_failure_rate=round(failed_audits / total_audits, 4) if total_audits else 0.0,
        manual_review_rate=round(review_audits / total_audits, 4) if total_audits else 0.0,
        latency_histogram=histogram,
    )


@router.get("/export.csv")
def export_analytics_csv(
    ctx: AuthContext = Depends(require_auth),
    db: Session = Depends(get_db_session),
) -> Response:
    rows = db.execute(
        select(
            Call.call_id,
            Call.agent_id,
            Call.status,
            Call.is_simulated,
            Call.call_timestamp,
            AuditResult.audit_status,
            AuditResult.final_severity,
            AuditResult.risk_score,
            AuditResult.processing_latency_ms,
        )
        .outerjoin(AuditResult, Call.call_id == AuditResult.call_id)
        .where(Call.org_id == ctx.org_id)
        .order_by(desc(Call.created_at))
        .limit(5000)
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "call_id",
            "agent_id",
            "processing_status",
            "is_simulated",
            "call_timestamp",
            "audit_status",
            "final_severity",
            "risk_score",
            "latency_ms",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row.call_id,
                row.agent_id,
                row.status,
                row.is_simulated,
                row.call_timestamp.isoformat(),
                row.audit_status or "",
                row.final_severity or "",
                row.risk_score if row.risk_score is not None else 0.0,
                row.processing_latency_ms if row.processing_latency_ms is not None else "",
            ]
        )

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="voiceguard-audit-report.csv"'},
    )


@router.post("/evaluate")
def run_benchmark_evaluation(_ctx: AuthContext = Depends(require_auth)) -> dict:
    """
    Runs precision/recall/F1/FPR evaluation against the labeled synthetic dataset
    inside an isolated in-memory database so live audit data is untouched.
    """
    engine = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with SessionLocal() as isolated_db:
        sync_policies_to_db(isolated_db)
        report = evaluate_detection_pipeline(isolated_db)
    engine.dispose()

    return {
        "total_samples": report.total_samples,
        "true_positives": report.true_positives,
        "false_positives": report.false_positives,
        "true_negatives": report.true_negatives,
        "false_negatives": report.false_negatives,
        "precision": report.precision,
        "recall": report.recall,
        "f1_score": report.f1_score,
        "false_positive_rate": report.false_positive_rate,
        "policy_match_accuracy": report.policy_match_accuracy,
        "details": report.details,
    }
