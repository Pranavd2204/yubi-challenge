import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { api, getOperatorSession } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingPanel } from "../components/States";
import type { CallDetail, ViolationItem } from "../types/audit";

function formatTurnTime(turnIdx: number, offsetMs: number | null): string {
  const sec = offsetMs != null ? Math.floor(offsetMs / 1000) : turnIdx * 5;
  const mm = String(Math.floor(sec / 60)).padStart(2, "0");
  const ss = String(sec % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

function renderHighlightedText(text: string, violations: ViolationItem[]) {
  if (violations.length === 0) return <span>{text}</span>;

  const spans: { phrase: string; status: string }[] = [];
  for (const v of violations) {
    const detProv = v.provenance?.deterministic as Record<string, unknown> | undefined;
    const matchedSpan = typeof detProv?.matched_span === "string" ? detProv.matched_span : null;
    if (matchedSpan && text.toLowerCase().includes(matchedSpan.toLowerCase())) {
      spans.push({ phrase: matchedSpan, status: v.finding_status });
    } else if (v.evidence && text.toLowerCase().includes(v.evidence.toLowerCase())) {
      spans.push({ phrase: v.evidence, status: v.finding_status });
    }
  }
  if (spans.length === 0) return <span>{text}</span>;

  const target = spans[0];
  const idx = text.toLowerCase().indexOf(target.phrase.toLowerCase());
  if (idx === -1) return <span>{text}</span>;

  const before = text.slice(0, idx);
  const match = text.slice(idx, idx + target.phrase.length);
  const after = text.slice(idx + target.phrase.length);

  // Coral red (#EE6047) for unsafe segments, Yellow (#DCDC5B) for warnings
  const chipClass =
    target.status === "UNCERTAIN"
      ? "bg-[#DCDC5B]/50 text-[#03142D] border border-[#DCDC5B]"
      : "bg-[#EE6047]/15 text-[#EE6047] border border-[#EE6047]/40";

  return (
    <>
      <span>{before}</span>
      <mark className={`mx-0.5 inline rounded px-1.5 py-0.5 font-semibold ${chipClass}`}>
        {match}
      </mark>
      <span>{after}</span>
    </>
  );
}

export function CallInspectorPage({
  refreshSignal,
  onCallUpdated,
}: {
  refreshSignal: number;
  onCallUpdated: () => void;
}) {
  const { callId } = useParams<{ callId: string }>();
  const navigate = useNavigate();
  const [detail, setDetail] = useState<CallDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function load() {
    if (!callId) return;
    setLoading(true);
    setError(null);
    try {
      const d = await api.getCallDetail(callId);
      setDetail(d);
      setNotes(d.audit_result?.reviewer_notes || "");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load call audit details");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [callId, refreshSignal]);

  const turns = detail?.transcript_turns ?? [];
  const violations = detail?.audit_result?.violations ?? [];

  const turnViolationMap = useMemo(() => {
    const map = new Map<number, ViolationItem[]>();
    for (const v of violations) {
      if (v.turn_index != null) {
        const list = map.get(v.turn_index) || [];
        list.push(v);
        map.set(v.turn_index, list);
      }
    }
    return map;
  }, [violations]);

  async function handleReview(
    decision: "CONFIRMED_VIOLATION" | "FALSE_POSITIVE" | "ESCALATED" | "RESOLVED"
  ) {
    if (!detail?.audit_result) return;
    setSubmitting(true);
    setActionMsg(null);
    const operator = getOperatorSession();
    try {
      await api.submitReview(detail.call_id, {
        decision,
        reviewer: operator.name,
        notes: notes.trim() || `Reviewed in Call Audit Details (${decision})`,
      });
      setActionMsg(`Incident updated: ${decision.replace(/_/g, " ")} by ${operator.name}`);
      await load();
      onCallUpdated();
    } catch (err) {
      setActionMsg(
        `Invariant Guard Blocked: ${err instanceof Error ? err.message : "Failed"}`
      );
    } finally {
      setSubmitting(false);
    }
  }

  function exportJson() {
    if (!detail) return;
    const blob = new Blob([JSON.stringify(detail, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${detail.call_id}-audit.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (loading && !detail) return <LoadingPanel label="Loading call audit details..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!detail) {
    return (
      <EmptyState
        title="Call not found"
        description="Return to Call Audits to pick a conversation."
      />
    );
  }

  const riskBreakdown = (detail.audit_result?.risk_breakdown || {}) as Record<string, unknown>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={() => navigate("/dashboard/audits")}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#03142D] hover:text-[#EE6047]"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Call Audits
        </button>

        <button
          onClick={exportJson}
          className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-[#03142D] hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" /> Export Audit JSON
        </button>
      </div>

      {/* Metadata Header Card (Dark Navy) */}
      <div className="rounded-lg bg-[#03142D] p-5 text-white shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="font-mono text-lg font-bold">{detail.call_id}</h1>
              <StatusBadge status={detail.audit_result?.audit_status || detail.status} />
              <SeverityBadge severity={detail.audit_result?.final_severity} />
              {detail.is_simulated && (
                <span className="rounded bg-[#DCDC5B] px-2 py-0.5 text-[10px] font-bold text-[#03142D]">
                  SIMULATED
                </span>
              )}
            </div>
            <p className="mt-1.5 text-xs text-slate-300">
              Agent: <span className="font-mono text-white">{detail.agent_id}</span> · AI
              Model:{" "}
              <span className="font-mono text-white">
                {detail.audit_result?.ai_model_name || "N/A"} (
                {detail.audit_result?.ai_model_version || "—"})
              </span>{" "}
              · Policy Bundle:{" "}
              <span className="font-mono text-[#DCDC5B]">
                v{detail.audit_result?.policy_bundle_version || "—"}
              </span>
            </p>
          </div>

          <div className="flex items-center gap-6 text-right">
            <div>
              <div className="text-[10px] uppercase tracking-wider text-slate-300">
                Turns / Duration
              </div>
              <div className="font-mono text-lg font-bold">
                {turns.length} turns (~{turns.length * 5}s)
              </div>
            </div>
            <div>
              <div className="text-[10px] uppercase tracking-wider text-slate-300">
                Risk Score
              </div>
              <div
                className={`font-mono text-2xl font-bold ${
                  (detail.audit_result?.risk_score ?? 0) >= 85
                    ? "text-[#EE6047]"
                    : (detail.audit_result?.risk_score ?? 0) >= 35
                    ? "text-[#DCDC5B]"
                    : "text-emerald-300"
                }`}
              >
                {detail.audit_result?.risk_score.toFixed(1) ?? "0.0"} / 100
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Audio player rendered ONLY when real audio_url exists */}
      {detail.audio_url && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-2 text-xs font-bold text-[#03142D]">Call Audio Recording</div>
          <audio controls src={detail.audio_url} className="w-full" />
        </div>
      )}

      {/* Main Split: Transcript + Policy Findings / Controls */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Conversation Transcript */}
        <div className="lg:col-span-7 rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between border-b border-slate-200 pb-3">
            <h2 className="text-sm font-bold text-[#03142D]">
              Conversation Transcript ({turns.length} turns)
            </h2>
            <div className="flex gap-2 text-[10px] font-semibold">
              <span className="rounded bg-[#EE6047]/15 px-2 py-0.5 text-[#EE6047]">
                Unsafe Highlight
              </span>
              <span className="rounded bg-[#DCDC5B]/50 px-2 py-0.5 text-[#03142D]">
                Warning Highlight
              </span>
            </div>
          </div>

          <div className="space-y-3">
            {turns.map((turn) => {
              const hits = turnViolationMap.get(turn.turn_index) || [];
              const hasConfirmed = hits.some((h) => h.finding_status === "CONFIRMED");
              const hasUncertain = hits.some((h) => h.finding_status === "UNCERTAIN");

              return (
                <div
                  key={turn.turn_index}
                  className={`rounded-lg border p-3.5 text-xs ${
                    hasConfirmed
                      ? "border-[#EE6047] bg-[#EE6047]/5"
                      : hasUncertain
                      ? "border-[#DCDC5B] bg-[#DCDC5B]/15"
                      : "border-slate-200 bg-slate-50"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-slate-500">
                        {formatTurnTime(turn.turn_index, turn.timestamp_offset_ms)}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                          turn.speaker === "AGENT"
                            ? "bg-[#03142D] text-white"
                            : "bg-slate-200 text-[#03142D]"
                        }`}
                      >
                        {turn.speaker}
                      </span>
                    </div>
                    {hits.map((h) => (
                      <span
                        key={h.id}
                        className="rounded bg-[#EE6047] px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white"
                      >
                        {h.policy_id} · {h.detection_method}
                      </span>
                    ))}
                  </div>
                  <p className="mt-2 leading-relaxed text-[#03142D]">
                    {renderHighlightedText(turn.text, hits)}
                  </p>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Column: Violations, Timeline, Risk & Reviewer Controls */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
              Policy Evaluation Results ({violations.length})
            </h3>
            {violations.length === 0 ? (
              <p className="text-xs text-slate-500">
                No policy violations detected for this conversation.
              </p>
            ) : (
              <div className="space-y-2.5">
                {violations.map((v) => (
                  <div
                    key={v.id}
                    className="rounded border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-[#03142D]">
                        {v.policy_id} (v{v.policy_version})
                      </span>
                      <SeverityBadge severity={v.severity} />
                    </div>
                    <div className="text-[11px] text-slate-600">
                      {v.violation_category} · {v.detection_method} · conf{" "}
                      {v.confidence_score != null ? v.confidence_score.toFixed(2) : "—"}
                    </div>
                    <div className="rounded border border-[#EE6047]/30 bg-white px-2.5 py-1.5 font-mono text-[11px] text-[#EE6047]">
                      {v.evidence}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
              Risk Aggregation & Audit Timeline
            </h3>
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="rounded bg-slate-50 p-2 border border-slate-200">
                <div className="text-[10px] text-slate-500">Peak</div>
                <div className="font-mono font-bold text-[#03142D]">
                  {String(riskBreakdown.peak_score ?? 0)}
                </div>
              </div>
              <div className="rounded bg-slate-50 p-2 border border-slate-200">
                <div className="text-[10px] text-slate-500">Bonus</div>
                <div className="font-mono font-bold text-[#03142D]">
                  +{String(riskBreakdown.accumulation_bonus ?? 0)}
                </div>
              </div>
              <div className="rounded bg-slate-50 p-2 border border-slate-200">
                <div className="text-[10px] text-slate-500">Critical Floor</div>
                <div className="font-mono font-bold text-[#EE6047]">
                  {riskBreakdown.critical_floor_applied ? ">= 85" : "N/A"}
                </div>
              </div>
            </div>

            <div className="space-y-1.5 max-h-40 overflow-y-auto">
              {detail.audit_trail.map((ev) => (
                <div
                  key={ev.id}
                  className="flex items-center justify-between rounded bg-slate-50 px-2.5 py-1.5 text-[11px]"
                >
                  <span className="font-mono font-semibold text-[#03142D]">{ev.stage}</span>
                  <span className="text-slate-500">
                    {ev.actor} · {new Date(ev.created_at).toLocaleTimeString()}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
              Reviewer Notes & Incident Resolution
            </h3>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Document review rationale..."
              className="w-full rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D] focus:border-[#03142D] focus:outline-none"
            />
            {actionMsg && (
              <div className="rounded border border-[#03142D]/20 bg-slate-50 px-3 py-2 text-xs text-[#03142D]">
                {actionMsg}
              </div>
            )}
            {detail.audit_result && (
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => handleReview("CONFIRMED_VIOLATION")}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 rounded bg-[#EE6047] px-3 py-1.5 text-[11px] font-semibold text-white"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Confirm
                </button>
                <button
                  onClick={() => handleReview("FALSE_POSITIVE")}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 px-3 py-1.5 text-[11px] font-semibold text-[#03142D]"
                >
                  <XCircle className="h-3.5 w-3.5" /> False Positive
                </button>
                <button
                  onClick={() => handleReview("ESCALATED")}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 rounded bg-[#DCDC5B] px-3 py-1.5 text-[11px] font-semibold text-[#03142D]"
                >
                  <ShieldAlert className="h-3.5 w-3.5" /> Needs Review
                </button>
                <button
                  onClick={() => handleReview("RESOLVED")}
                  disabled={submitting}
                  className="inline-flex items-center gap-1 rounded bg-[#03142D] px-3 py-1.5 text-[11px] font-semibold text-white"
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> Resolve
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
