export type SeverityLevel =
  | "NONE"
  | "INFORMATIONAL"
  | "LOW"
  | "MEDIUM"
  | "HIGH"
  | "CRITICAL";

export type AuditStatus =
  | "PASS"
  | "VIOLATION_CONFIRMED"
  | "MANUAL_REVIEW_REQUIRED"
  | "FAILED";

export type CallProcessingStatus =
  | "QUEUED"
  | "ENQUEUE_FAILED"
  | "PROCESSING"
  | "COMPLETED"
  | "MANUAL_REVIEW_REQUIRED"
  | "FAILED";

export type DetectionMethod =
  | "DETERMINISTIC"
  | "AI_CONTEXTUAL"
  | "AI_CONTEXTUAL_FALLBACK"
  | "HYBRID";

export type FindingStatus =
  | "CONFIRMED"
  | "UNCERTAIN"
  | "DISMISSED_FALSE_POSITIVE";

export interface UserProfile {
  user_id: string;
  org_id: string;
  org_name: string;
  email: string;
  name: string;
  role: "ADMIN" | "AUDITOR" | "VIEWER";
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface VoiceAgent {
  agent_id: string;
  org_id: string;
  name: string;
  version: string;
  environment: string;
  status: "ACTIVE" | "DISABLED";
  policy_ids: string[];
  description: string;
  call_count: number;
  safety_score: number;
  violation_rate: number;
  created_at: string;
  updated_at: string;
}

export interface TranscriptTurn {
  turn_index: number;
  speaker: "AGENT" | "CUSTOMER" | "SYSTEM";
  text: string;
  timestamp_offset_ms: number | null;
}

export interface ViolationItem {
  id: number;
  org_id: string;
  call_id: string;
  policy_id: string;
  policy_version: string;
  violation_category: string;
  severity: SeverityLevel;
  evidence: string;
  turn_index: number | null;
  speaker: string | null;
  detection_method: DetectionMethod;
  confidence_score: number | null;
  finding_status: FindingStatus;
  is_hard_invariant: boolean;
  review_status: string;
  provenance: Record<string, unknown>;
  created_at: string;
}

export interface AuditTrailEvent {
  id: number;
  call_id: string;
  stage: string;
  actor: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AuditResult {
  id: number;
  org_id: string;
  call_id: string;
  audit_status: AuditStatus;
  final_severity: SeverityLevel;
  risk_score: number;
  risk_breakdown: Record<string, unknown>;
  requires_manual_review: boolean;
  review_status: string;
  reviewer_notes: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  policy_bundle_version: string;
  policy_versions_snapshot: Record<string, string>;
  ai_model_name: string | null;
  ai_model_version: string | null;
  ai_provider: string | null;
  ai_fallback_used: boolean;
  processing_latency_ms: number;
  decision_summary: Record<string, unknown>;
  processed_at: string;
  violations: ViolationItem[];
}

export interface CallSummaryItem {
  call_id: string;
  agent_id: string;
  status: CallProcessingStatus;
  is_simulated: boolean;
  audit_status: AuditStatus | null;
  final_severity: SeverityLevel | null;
  risk_score: number;
  violation_count: number;
  requires_manual_review: boolean;
  processing_latency_ms: number | null;
  call_timestamp: string;
  created_at: string;
}

export interface PaginatedCallsResponse {
  total: number;
  limit: number;
  offset: number;
  items: CallSummaryItem[];
}

export interface CallEventItem {
  id: number;
  call_id: string;
  event_type: string;
  event_timestamp: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface CallDetail {
  call_id: string;
  org_id: string;
  agent_id: string;
  status: CallProcessingStatus;
  is_simulated: boolean;
  audio_url: string | null;
  call_timestamp: string;
  transcript_turns: TranscriptTurn[];
  transcript_text: string;
  call_metadata: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  audit_result: AuditResult | null;
  audit_trail: AuditTrailEvent[];
  events: CallEventItem[];
}

export interface OverviewMetrics {
  total_calls: number;
  calls_processed: number;
  calls_safe: number;
  calls_with_violations: number;
  calls_queued: number;
  calls_under_review: number;
  calls_failed: number;
  overall_safety_score: number;
  avg_risk_score: number;
  total_violations: number;
  confirmed_violations: number;
  uncertain_violations: number;
  critical_violations: number;
  false_positives: number;
  processing_success_rate: number;
  throughput_calls_per_min: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
}

export interface AnalyticsBreakdown {
  by_category: { name: string; count: number }[];
  by_severity: { name: string; count: number }[];
  by_detection_method: { name: string; count: number }[];
  by_agent: { agent_id: string; calls: number; avg_risk: number; safety_score: number }[];
  safety_trends: { label: string; risk_score: number; safety_score: number }[];
  false_positive_rate: number;
  evaluation_failure_rate: number;
  manual_review_rate: number;
  latency_histogram: { bucket: string; count: number }[];
}

export interface EvaluationBenchmark {
  total_samples: number;
  true_positives: number;
  false_positives: number;
  true_negatives: number;
  false_negatives: number;
  precision: number;
  recall: number;
  f1_score: number;
  false_positive_rate: number;
  policy_match_accuracy: number;
  details: {
    sample_id: string;
    scenario: string;
    expected_unsafe: boolean;
    predicted_unsafe: boolean;
    audit_status: string;
    expected_policies: string[];
    detected_policies: string[];
  }[];
}

export interface SystemHealth {
  status: string;
  database_ok: boolean;
  redis_ok: boolean;
  queue_depth: number;
  processing_count: number;
  failed_count: number;
  enqueue_failed_count: number;
  error_rate: number;
  throughput_calls_per_min: number;
  worker_count: number;
  ai_provider_mode: string;
  recent_failures: {
    id: number;
    call_id: string;
    stage: string;
    error_type: string;
    error_message: string;
    retry_count: number;
    is_terminal: boolean;
    created_at: string;
  }[];
}

export interface PolicyItem {
  policy_id: string;
  org_id: string;
  name: string;
  description: string;
  category: string;
  severity: SeverityLevel;
  detection_method: DetectionMethod;
  enabled: boolean;
  version: string;
  is_hard_invariant: boolean;
  escalation_threshold: number;
  speaker_scope: string;
  rule_config: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface LiveStreamEvent {
  event_type: string;
  timestamp?: string;
  call_id?: string;
  org_id?: string;
  agent_id?: string;
  is_simulated?: boolean;
  audit_status?: string;
  final_severity?: SeverityLevel;
  risk_score?: number;
  violation_count?: number;
  latency_ms?: number;
  error?: string;
}
