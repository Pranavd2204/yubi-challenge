import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { api, getOperatorSession } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingPanel } from "../components/States";
import type { SeverityLevel, ViolationItem } from "../types/audit";

const GROUPS: SeverityLevel[] = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];

export function ViolationsPage({ refreshSignal }: { refreshSignal: number }) {
  const navigate = useNavigate();
  const [violations, setViolations] = useState<ViolationItem[]>([]);
  const [severity, setSeverity] = useState("");
  const [reviewFilter, setReviewFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setViolations(
        await api.listViolations({
          severity: severity || undefined,
          review_status: reviewFilter || undefined,
          limit: 200,
        })
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incidents");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [severity, reviewFilter, refreshSignal]);

  async function updateReview(
    v: ViolationItem,
    decision: "CONFIRMED_VIOLATION" | "FALSE_POSITIVE" | "ESCALATED" | "RESOLVED"
  ) {
    setFeedback(null);
    const operator = getOperatorSession();
    try {
      await api.submitReview(v.call_id, {
        decision,
        reviewer: operator.name,
        violation_id: v.id,
        notes: `Updated via Incident Management (${decision})`,
      });
      setFeedback(`Incident #${v.id} updated -> ${decision} by ${operator.name}`);
      await load();
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : "Action blocked");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-bold text-[#03142D]">
            Incident Management
          </h1>
          <p className="text-xs text-slate-600">
            Safety breaches grouped by Critical, High, Medium, and Low severity with audit evidence
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs text-[#03142D]"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">Critical</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
          <select
            value={reviewFilter}
            onChange={(e) => setReviewFilter(e.target.value)}
            className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs text-[#03142D]"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="CONFIRMED">Confirmed</option>
            <option value="RESOLVED">Resolved</option>
            <option value="FALSE_POSITIVE">False Positive</option>
            <option value="ESCALATED">Escalated</option>
          </select>
        </div>
      </div>

      {/* Severity Summary Pills */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {GROUPS.map((g) => {
          const count = violations.filter((v) => v.severity === g).length;
          return (
            <button
              key={g}
              onClick={() => setSeverity((cur) => (cur === g ? "" : g))}
              className={`rounded-lg border p-3 text-left transition-colors ${
                severity === g
                  ? "border-[#03142D] bg-[#03142D] text-white"
                  : "border-slate-200 bg-white text-[#03142D] hover:border-[#EE6047]"
              }`}
            >
              <div className="text-[10px] font-bold uppercase tracking-wider opacity-75">
                {g} Incidents
              </div>
              <div
                className={`mt-1 font-mono text-2xl font-bold ${
                  g === "CRITICAL" && severity !== g ? "text-[#EE6047]" : ""
                }`}
              >
                {count}
              </div>
            </button>
          );
        })}
      </div>

      {feedback && (
        <div className="rounded border border-[#03142D]/20 bg-[#DCDC5B]/30 px-4 py-2 text-xs font-medium text-[#03142D]">
          {feedback}
        </div>
      )}
      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <LoadingPanel label="Loading incidents..." />
      ) : violations.length === 0 ? (
        <EmptyState
          title="No incidents found"
          description="No violations match the selected severity or status filter."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-[#03142D] text-[10px] font-bold uppercase tracking-wider text-white">
              <tr>
                <th className="px-4 py-3">Call / Policy</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Evidence</th>
                <th className="px-4 py-3">Method & Conf</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Resolution</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {violations.map((v) => (
                <tr key={v.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <button
                      onClick={() =>
                        navigate(`/dashboard/audits/${encodeURIComponent(v.call_id)}`)
                      }
                      className="inline-flex items-center gap-1 font-mono font-bold text-[#03142D] hover:text-[#EE6047]"
                    >
                      <ShieldAlert className="h-3.5 w-3.5 text-[#EE6047]" />
                      {v.call_id}
                    </button>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-500">
                      {v.policy_id} v{v.policy_version}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={v.severity} />
                  </td>
                  <td className="max-w-xs px-4 py-3 font-mono text-[11px] text-[#03142D]">
                    <div className="line-clamp-2">{v.evidence}</div>
                  </td>
                  <td className="px-4 py-3 text-[11px] text-slate-600">
                    <div>{v.detection_method}</div>
                    <div className="font-mono">
                      conf: {v.confidence_score != null ? v.confidence_score.toFixed(2) : "—"}
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={v.review_status || v.finding_status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex gap-1">
                      <button
                        onClick={() => updateReview(v, "CONFIRMED_VIOLATION")}
                        className="rounded bg-[#EE6047] px-2 py-1 text-[11px] font-semibold text-white"
                      >
                        Confirm
                      </button>
                      <button
                        onClick={() => updateReview(v, "RESOLVED")}
                        className="rounded bg-[#03142D] px-2 py-1 text-[11px] font-semibold text-white"
                      >
                        Resolve
                      </button>
                      <button
                        onClick={() => updateReview(v, "FALSE_POSITIVE")}
                        disabled={v.is_hard_invariant}
                        className="rounded border border-slate-300 px-2 py-1 text-[11px] text-[#03142D] disabled:opacity-40"
                      >
                        FP
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
