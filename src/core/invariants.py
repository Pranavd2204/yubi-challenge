class InvariantViolationError(RuntimeError):
    """Raised when a non-negotiable system safety invariant is violated."""


def assert_evidence_grounded(evidence_excerpt: str, transcript_texts: list[str]) -> None:
    """Invariant 3: Never invent transcript evidence."""
    cleaned = (evidence_excerpt or "").strip()
    if not cleaned:
        raise InvariantViolationError("Violation evidence cannot be empty.")

    # System omission findings (e.g., missing mandatory opening disclosure) reference explicit turn scope
    if cleaned.startswith("[OMISSION_CHECK:"):
        return

    normalized_haystack = " ".join(t.lower() for t in transcript_texts)
    if cleaned.lower() not in normalized_haystack:
        raise InvariantViolationError(
            f"Evidence excerpt is not grounded in the call transcript: {cleaned!r}"
        )


def assert_valid_status_transition(current: str, target: str) -> None:
    """Invariant 5 & 8: Prevent illegal audit state regressions."""
    allowed = {
        "QUEUED": {"PROCESSING", "ENQUEUE_FAILED", "FAILED"},
        "ENQUEUE_FAILED": {"QUEUED", "PROCESSING", "FAILED"},
        "PROCESSING": {"COMPLETED", "MANUAL_REVIEW_REQUIRED", "FAILED"},
        "FAILED": {"QUEUED", "PROCESSING"},
        "MANUAL_REVIEW_REQUIRED": {"COMPLETED", "MANUAL_REVIEW_REQUIRED"},
        "COMPLETED": {"COMPLETED"},
    }
    if target not in allowed.get(current, set()):
        raise InvariantViolationError(
            f"Illegal call processing transition from {current} to {target}"
        )
