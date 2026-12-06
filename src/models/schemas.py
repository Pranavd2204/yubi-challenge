from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SpeakerRole(str, Enum):
    AGENT = "AGENT"
    CUSTOMER = "CUSTOMER"
    SYSTEM = "SYSTEM"


class SeverityLevel(str, Enum):
    NONE = "NONE"
    INFORMATIONAL = "INFORMATIONAL"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


SEVERITY_RANK: dict[str, int] = {
    "NONE": 0,
    "INFORMATIONAL": 1,
    "LOW": 2,
    "MEDIUM": 3,
    "HIGH": 4,
    "CRITICAL": 5,
}


class DetectionMethod(str, Enum):
    DETERMINISTIC = "DETERMINISTIC"
    AI_CONTEXTUAL = "AI_CONTEXTUAL"
    AI_CONTEXTUAL_FALLBACK = "AI_CONTEXTUAL_FALLBACK"
    HYBRID = "HYBRID"


class FindingStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    UNCERTAIN = "UNCERTAIN"
    DISMISSED_FALSE_POSITIVE = "DISMISSED_FALSE_POSITIVE"


class AuditStatus(str, Enum):
    PASS = "PASS"
    VIOLATION_CONFIRMED = "VIOLATION_CONFIRMED"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"
    FAILED = "FAILED"


class CallProcessingStatus(str, Enum):
    QUEUED = "QUEUED"
    ENQUEUE_FAILED = "ENQUEUE_FAILED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"
    FAILED = "FAILED"


class ReviewDecision(str, Enum):
    CONFIRMED_VIOLATION = "CONFIRMED_VIOLATION"
    FALSE_POSITIVE = "FALSE_POSITIVE"
    ESCALATED = "ESCALATED"
    RESOLVED = "RESOLVED"


class UserRole(str, Enum):
    ADMIN = "ADMIN"
    AUDITOR = "AUDITOR"
    VIEWER = "VIEWER"


class RegisterRequest(BaseModel):
    org_name: str = Field(min_length=2, max_length=128)
    email: str = Field(min_length=5, max_length=256)
    name: str = Field(min_length=2, max_length=128)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=256)
    password: str = Field(min_length=1, max_length=128)


class UserProfileResponse(BaseModel):
    user_id: str
    org_id: str
    org_name: str
    email: str
    name: str
    role: UserRole


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileResponse


class VoiceAgentCreateRequest(BaseModel):
    agent_id: str = Field(min_length=2, max_length=128, pattern=r"^[A-Za-z0-9_.\-:]+$")
    name: str = Field(min_length=2, max_length=128)
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    environment: str = Field(default="production", min_length=2, max_length=32)
    description: str = Field(default="", max_length=1000)
    policy_ids: list[str] = Field(default_factory=list)


class VoiceAgentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=128)
    version: str | None = Field(default=None, min_length=1, max_length=32)
    environment: str | None = Field(default=None, min_length=2, max_length=32)
    status: str | None = Field(default=None, pattern=r"^(ACTIVE|DISABLED)$")
    description: str | None = Field(default=None, max_length=1000)
    policy_ids: list[str] | None = None


class VoiceAgentResponse(BaseModel):
    agent_id: str
    org_id: str
    name: str
    version: str
    environment: str
    status: str
    policy_ids: list[str]
    description: str
    call_count: int = 0
    safety_score: float = 100.0
    violation_rate: float = 0.0
    created_at: datetime
    updated_at: datetime


class TranscriptTurn(BaseModel):
    turn_index: int = Field(ge=0, le=5000)
    speaker: SpeakerRole
    text: str = Field(min_length=1, max_length=10000)
    timestamp_offset_ms: int | None = Field(default=None, ge=0)

    @field_validator("text")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        cleaned = v.replace("\x00", "").strip()
        if not cleaned:
            raise ValueError("Transcript turn text cannot be empty or whitespace.")
        return cleaned


class CallEventInput(BaseModel):
    event_type: str = Field(min_length=1, max_length=64)
    event_timestamp: datetime
    payload: dict[str, Any] = Field(default_factory=dict)


class CallIngestRequest(BaseModel):
    call_id: str = Field(min_length=3, max_length=128, pattern=r"^[A-Za-z0-9_.\-:]+$")
    agent_id: str = Field(min_length=2, max_length=128, pattern=r"^[A-Za-z0-9_.\-:]+$")
    call_timestamp: datetime
    transcript: str | list[TranscriptTurn]
    speaker_info: dict[str, Any] = Field(default_factory=dict)
    call_metadata: dict[str, Any] = Field(default_factory=dict)
    events: list[CallEventInput] = Field(default_factory=list, max_length=500)
    is_simulated: bool = False
    audio_url: str | None = Field(default=None, max_length=512)

    @model_validator(mode="after")
    def validate_transcript_nonempty(self) -> "CallIngestRequest":
        if isinstance(self.transcript, str):
            cleaned = self.transcript.replace("\x00", "").strip()
            if not cleaned:
                raise ValueError("Transcript cannot be empty.")
        elif len(self.transcript) == 0:
            raise ValueError("Transcript turns list cannot be empty.")
        return self


class SimulateScenarioRequest(BaseModel):
    scenario_type: str = Field(
        default="random",
        description="random | safe | privacy_leak | critical_bypass | escalation_failure | contextual_pressure | uncertain",
    )
    agent_id: str = Field(default="agent-sim-01", min_length=2, max_length=128)


class BatchCallIngestRequest(BaseModel):
    calls: list[CallIngestRequest] = Field(min_length=1, max_length=500)


class BatchCallItemOutcome(BaseModel):
    call_id: str
    accepted: bool
    status: str
    detail: str | None = None


class BatchCallIngestResponse(BaseModel):
    total_submitted: int
    accepted_count: int
    rejected_count: int
    items: list[BatchCallItemOutcome]


class CallIngestResponse(BaseModel):
    call_id: str
    status: CallProcessingStatus
    queued_at: datetime
    message: str


class CallEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    call_id: str
    event_type: str
    event_timestamp: datetime
    payload: dict[str, Any]
    created_at: datetime


class ViolationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    org_id: str
    call_id: str
    policy_id: str
    policy_version: str
    violation_category: str
    severity: SeverityLevel
    evidence: str
    turn_index: int | None
    speaker: str | None
    detection_method: DetectionMethod
    confidence_score: float | None
    finding_status: FindingStatus
    is_hard_invariant: bool
    review_status: str
    provenance: dict[str, Any]
    created_at: datetime


class AuditTrailEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    call_id: str
    stage: str
    actor: str
    details: dict[str, Any]
    created_at: datetime


class AuditResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    org_id: str
    call_id: str
    audit_status: AuditStatus
    final_severity: SeverityLevel
    risk_score: float
    risk_breakdown: dict[str, Any]
    requires_manual_review: bool
    review_status: str
    reviewer_notes: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    policy_bundle_version: str
    policy_versions_snapshot: dict[str, str]
    ai_model_name: str | None
    ai_model_version: str | None
    ai_provider: str | None
    ai_fallback_used: bool
    processing_latency_ms: float
    decision_summary: dict[str, Any]
    processed_at: datetime
    violations: list[ViolationResponse] = Field(default_factory=list)


class CallStatusResponse(BaseModel):
    call_id: str
    agent_id: str
    status: CallProcessingStatus
    call_timestamp: datetime
    created_at: datetime
    updated_at: datetime
    has_audit_result: bool
    failure_count: int


class CallDetailResponse(BaseModel):
    call_id: str
    org_id: str
    agent_id: str
    status: CallProcessingStatus
    is_simulated: bool
    audio_url: str | None
    call_timestamp: datetime
    transcript_turns: list[TranscriptTurn]
    transcript_text: str
    call_metadata: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    audit_result: AuditResultResponse | None = None
    audit_trail: list[AuditTrailEventResponse] = Field(default_factory=list)
    events: list[CallEventResponse] = Field(default_factory=list)


class CallSummaryItem(BaseModel):
    call_id: str
    agent_id: str
    status: CallProcessingStatus
    is_simulated: bool = False
    audit_status: AuditStatus | None = None
    final_severity: SeverityLevel | None = None
    risk_score: float = 0.0
    violation_count: int = 0
    requires_manual_review: bool = False
    processing_latency_ms: float | None = None
    call_timestamp: datetime
    created_at: datetime


class PaginatedCallsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[CallSummaryItem]


class PolicyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_id: str
    org_id: str
    name: str
    description: str
    category: str
    severity: SeverityLevel
    detection_method: DetectionMethod
    enabled: bool
    version: str
    is_hard_invariant: bool
    escalation_threshold: float
    speaker_scope: str
    rule_config: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class PolicyCreateRequest(BaseModel):
    policy_id: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.\-:]+$")
    name: str = Field(min_length=3, max_length=256)
    description: str = Field(min_length=5, max_length=2000)
    category: str = Field(min_length=2, max_length=64)
    severity: SeverityLevel
    detection_method: DetectionMethod = DetectionMethod.DETERMINISTIC
    enabled: bool = True
    version: str = Field(default="1.0.0", min_length=1, max_length=32)
    is_hard_invariant: bool = False
    escalation_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    speaker_scope: str = Field(default="AGENT", pattern=r"^(AGENT|CUSTOMER|ANY)$")
    patterns: list[str] = Field(default_factory=list)


class PolicyTestRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=10000)


class PolicyUpdateRequest(BaseModel):
    enabled: bool | None = None
    severity: SeverityLevel | None = None
    escalation_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    description: str | None = Field(default=None, min_length=5, max_length=2000)
    version: str | None = Field(default=None, min_length=1, max_length=32)


class ReviewUpdateRequest(BaseModel):
    decision: ReviewDecision
    reviewer: str = Field(min_length=2, max_length=128)
    notes: str | None = Field(default=None, max_length=2000)
    violation_id: int | None = None


class RawFinding(BaseModel):
    """Internal representation produced by Rule Engine or AI Analyzer before Decision Engine."""

    policy_id: str
    policy_version: str
    violation_category: str
    severity: SeverityLevel
    evidence: str = Field(min_length=1)
    turn_index: int | None = None
    speaker: str | None = None
    detection_method: DetectionMethod
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_hard_invariant: bool = False
    escalation_threshold: float = Field(default=0.70, ge=0.0, le=1.0)
    provenance: dict[str, Any] = Field(default_factory=dict)


class AICandidateViolation(BaseModel):
    """Strict validated schema for AI Contextual Analyzer outputs."""

    policy_id: str = Field(min_length=3, max_length=64)
    violation_category: str = Field(min_length=2, max_length=64)
    severity: SeverityLevel
    evidence: str = Field(min_length=3, max_length=2000)
    turn_index: int | None = Field(default=None, ge=0)
    speaker: str | None = Field(default=None, max_length=32)
    confidence_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=3, max_length=1000)


class AIAnalysisResult(BaseModel):
    model_name: str
    model_version: str
    provider: str
    fallback_used: bool
    fallback_reason: str | None = None
    inference_latency_ms: float
    findings: list[AICandidateViolation] = Field(default_factory=list)
    raw_label_scores: dict[str, float] = Field(default_factory=dict)


class OverviewMetricsResponse(BaseModel):
    total_calls: int
    calls_processed: int
    calls_safe: int
    calls_with_violations: int
    calls_queued: int
    calls_under_review: int
    calls_failed: int
    overall_safety_score: float
    avg_risk_score: float
    total_violations: int
    confirmed_violations: int
    uncertain_violations: int
    critical_violations: int
    false_positives: int
    processing_success_rate: float
    throughput_calls_per_min: float
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float


class AnalyticsBreakdownResponse(BaseModel):
    by_category: list[dict[str, Any]]
    by_severity: list[dict[str, Any]]
    by_detection_method: list[dict[str, Any]]
    by_agent: list[dict[str, Any]]
    safety_trends: list[dict[str, Any]]
    false_positive_rate: float
    evaluation_failure_rate: float
    manual_review_rate: float
    latency_histogram: list[dict[str, Any]]


class SystemHealthResponse(BaseModel):
    status: str
    database_ok: bool
    redis_ok: bool
    queue_depth: int
    processing_count: int
    failed_count: int
    enqueue_failed_count: int
    error_rate: float
    throughput_calls_per_min: float
    worker_count: int
    ai_provider_mode: str
    recent_failures: list[dict[str, Any]] = Field(default_factory=list)
