from prometheus_client import Counter, Gauge, Histogram

CALLS_INGESTED_TOTAL = Counter(
    "yubi_calls_ingested_total",
    "Total calls accepted into the ingestion pipeline",
    ["source", "status"],
)

CALLS_PROCESSED_TOTAL = Counter(
    "yubi_calls_processed_total",
    "Total calls processed by audit workers",
    ["audit_status"],
)

AUDIT_FAILURES_TOTAL = Counter(
    "yubi_audit_failures_total",
    "Total audit pipeline failures by stage",
    ["stage"],
)

VIOLATIONS_DETECTED_TOTAL = Counter(
    "yubi_violations_detected_total",
    "Total violations detected by severity and detection method",
    ["severity", "detection_method", "finding_status"],
)

AUDIT_LATENCY_SECONDS = Histogram(
    "yubi_audit_latency_seconds",
    "End-to-end audit processing duration in seconds",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

AI_INFERENCE_LATENCY_SECONDS = Histogram(
    "yubi_ai_inference_latency_seconds",
    "AI contextual analyzer inference duration in seconds",
    ["provider"],
    buckets=(0.005, 0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

QUEUE_DEPTH_GAUGE = Gauge(
    "yubi_queue_depth",
    "Number of calls currently queued for audit processing",
)

ACTIVE_WORKERS_GAUGE = Gauge(
    "yubi_active_workers",
    "Number of active audit workers observed",
)
