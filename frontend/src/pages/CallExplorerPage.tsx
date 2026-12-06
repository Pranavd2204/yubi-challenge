import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowUpDown, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { api } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner, LoadingPanel } from "../components/States";
import type { CallSummaryItem } from "../types/audit";

export function CallExplorerPage({ refreshSignal }: { refreshSignal: number }) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [calls, setCalls] = useState<CallSummaryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [agentFilter, setAgentFilter] = useState("");
  const [sortBy, setSortBy] = useState<"created_at" | "risk_score" | "call_timestamp">(
    "created_at"
  );
  const [sortDir, setSortDir] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(0);
  const limit = 15;

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const q = searchParams.get("search");
    if (q !== null) setSearch(q);
  }, [searchParams]);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listCalls({
        search: search || undefined,
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
        agent_id: agentFilter || undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        limit,
        offset: page * limit,
      });
      setCalls(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load call audits");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [statusFilter, severityFilter, sortBy, sortDir, page, refreshSignal]);

  const totalPages = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-xl font-bold text-[#03142D]">Call Audits</h1>
        <p className="text-xs text-slate-600">
          Search, filter, sort, and inspect audited autonomous voice-agent conversations
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-sm md:grid-cols-5">
        <div className="relative md:col-span-2">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                setPage(0);
                load();
              }
            }}
            placeholder="Search Call ID, Agent, or transcript..."
            className="w-full rounded border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-xs text-[#03142D] focus:border-[#03142D] focus:bg-white focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(0);
          }}
          className="rounded border border-slate-300 bg-white px-3 py-2 text-xs text-[#03142D]"
        >
          <option value="">All Statuses</option>
          <option value="COMPLETED">Completed</option>
          <option value="MANUAL_REVIEW_REQUIRED">Manual Review</option>
          <option value="QUEUED">Queued</option>
          <option value="FAILED">Failed</option>
        </select>
        <select
          value={severityFilter}
          onChange={(e) => {
            setSeverityFilter(e.target.value);
            setPage(0);
          }}
          className="rounded border border-slate-300 bg-white px-3 py-2 text-xs text-[#03142D]"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
          <option value="NONE">Safe (None)</option>
        </select>
        <div className="flex gap-2">
          <input
            value={agentFilter}
            onChange={(e) => setAgentFilter(e.target.value)}
            placeholder="Agent ID"
            className="w-full rounded border border-slate-300 bg-white px-2.5 py-2 text-xs text-[#03142D]"
          />
          <button
            onClick={() => {
              setPage(0);
              load();
            }}
            className="rounded bg-[#03142D] px-3 py-2 text-xs font-semibold text-white hover:opacity-90"
          >
            Filter
          </button>
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <LoadingPanel label="Loading call audits..." />
      ) : calls.length === 0 ? (
        <EmptyState
          title="No call audits match"
          description="Clear search filters or simulate a new voice-agent call."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-[#03142D] text-[10px] font-bold uppercase tracking-wider text-white">
              <tr>
                <th className="px-4 py-3">Call ID</th>
                <th className="px-4 py-3">Agent</th>
                <th className="px-4 py-3">
                  <button
                    onClick={() => {
                      setSortBy("call_timestamp");
                      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
                    }}
                    className="inline-flex items-center gap-1 hover:text-[#DCDC5B]"
                  >
                    Timestamp <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Safety Status</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">
                  <button
                    onClick={() => {
                      setSortBy("risk_score");
                      setSortDir((d) => (d === "desc" ? "asc" : "desc"));
                    }}
                    className="inline-flex items-center gap-1 hover:text-[#DCDC5B]"
                  >
                    Risk Score <ArrowUpDown className="h-3 w-3" />
                  </button>
                </th>
                <th className="px-4 py-3">Violations</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {calls.map((c) => (
                <tr key={c.call_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-mono font-semibold text-[#03142D]">
                    {c.call_id}
                    {c.is_simulated && (
                      <span className="ml-2 rounded bg-[#DCDC5B]/40 px-1.5 py-0.5 text-[9px] font-bold text-[#03142D]">
                        SIMULATED
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{c.agent_id}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-slate-500">
                    {new Date(c.call_timestamp).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={c.audit_status || c.status} />
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={c.final_severity} />
                  </td>
                  <td className="px-4 py-3 font-mono font-bold tabular-nums text-[#03142D]">
                    {c.risk_score.toFixed(1)}
                  </td>
                  <td className="px-4 py-3 tabular-nums text-slate-700">
                    {c.violation_count}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() =>
                        navigate(`/dashboard/audits/${encodeURIComponent(c.call_id)}`)
                      }
                      className="rounded border border-[#EE6047] px-2.5 py-1 text-[11px] font-semibold text-[#EE6047] hover:bg-[#EE6047] hover:text-white"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
            <span>
              Showing {page * limit + 1}–{Math.min((page + 1) * limit, total)} of {total} calls
            </span>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                disabled={page === 0}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <span className="font-mono font-semibold">
                {page + 1} / {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                disabled={page + 1 >= totalPages}
                className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs disabled:opacity-40"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
