import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  PhoneCall,
  ShieldCheck,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";
import { EmptyState, ErrorBanner, LoadingPanel } from "../components/States";
import type {
  AnalyticsBreakdown,
  CallSummaryItem,
  OverviewMetrics,
} from "../types/audit";

const DEMO_VOLUME_DATA = [
  { day: "Mon", calls: 98400, violations: 18, compliance: 98.4 },
  { day: "Tue", calls: 101200, violations: 14, compliance: 98.6 },
  { day: "Wed", calls: 99600, violations: 15, compliance: 98.5 },
  { day: "Thu", calls: 103100, violations: 11, compliance: 98.9 },
  { day: "Fri", calls: 100000, violations: 12, compliance: 98.7 },
];

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "#EE6047",
  HIGH: "#F97316",
  MEDIUM: "#DCDC5B",
  LOW: "#03142D",
  NONE: "#94A3B8",
};

export function OverviewPage({ refreshSignal }: { refreshSignal: number }) {
  const navigate = useNavigate();
  const [dataMode, setDataMode] = useState<"live" | "demo_scale">("live");
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [breakdown, setBreakdown] = useState<AnalyticsBreakdown | null>(null);
  const [recentCalls, setRecentCalls] = useState<CallSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [ov, bd, callsRes] = await Promise.all([
        api.getOverview(),
        api.getBreakdown(),
        api.listCalls({ limit: 8, offset: 0 }),
      ]);
      setOverview(ov);
      setBreakdown(bd);
      setRecentCalls(callsRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [refreshSignal]);

  if (loading && !overview) return <LoadingPanel />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!overview) return null;

  const isDemo = dataMode === "demo_scale";
  const kpiTotal = isDemo ? "100,000" : overview.total_calls.toLocaleString();
  const kpiAudited = isDemo ? "100,000" : overview.calls_processed.toLocaleString();
  const kpiCompliance = isDemo
    ? "98.7%"
    : `${
        overview.calls_processed > 0
          ? ((overview.calls_safe / overview.calls_processed) * 100).toFixed(1)
          : "100.0"
      }%`;
  const kpiCritical = isDemo ? "12" : overview.critical_violations.toLocaleString();

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-bold text-[#03142D]">
            Safety & Compliance Overview
          </h1>
          <p className="text-xs text-slate-600">
            Continuous voice-agent auditing, violation tracking, and invariant verification
          </p>
        </div>

        <div className="inline-flex rounded border border-slate-300 bg-white p-0.5 text-xs">
          <button
            onClick={() => setDataMode("live")}
            className={`rounded px-3 py-1 font-semibold ${
              dataMode === "live"
                ? "bg-[#03142D] text-white"
                : "text-slate-600 hover:text-[#03142D]"
            }`}
          >
            Live Backend ({overview.total_calls})
          </button>
          <button
            onClick={() => setDataMode("demo_scale")}
            className={`rounded px-3 py-1 font-semibold ${
              dataMode === "demo_scale"
                ? "bg-[#EE6047] text-white"
                : "text-slate-600 hover:text-[#03142D]"
            }`}
          >
            Demo 100k Scale View
          </button>
        </div>
      </div>

      {/* 4 Required KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Total Calls Today"
          value={kpiTotal}
          badge={isDemo ? "DEMO DATA" : "LIVE DB"}
          sublabel={isDemo ? "Target daily call volume" : `${overview.calls_queued} queued`}
          icon={<PhoneCall className="h-4 w-4" />}
        />
        <MetricCard
          label="Calls Audited"
          value={kpiAudited}
          badge={isDemo ? "DEMO DATA" : "100% COVERAGE"}
          sublabel={`Avg latency ${overview.avg_latency_ms} ms (P95 ${overview.p95_latency_ms} ms)`}
          icon={<CheckCircle2 className="h-4 w-4" />}
        />
        <MetricCard
          label="Policy Compliance Rate"
          value={kpiCompliance}
          badge={isDemo ? "DEMO DATA" : `RISK ${overview.avg_risk_score}`}
          accent="navy"
          sublabel={`${overview.calls_safe} safe · ${overview.calls_under_review} under review`}
          icon={<ShieldCheck className="h-4 w-4" />}
        />
        <MetricCard
          label="Critical Violations"
          value={kpiCritical}
          badge={isDemo ? "DEMO DATA" : "HARD INVARIANT"}
          accent="coral"
          sublabel={`${overview.confirmed_violations} confirmed total findings`}
          icon={<AlertOctagon className="h-4 w-4" />}
        />
      </div>

      {/* Safety Analytics Charts */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
              {isDemo ? "Daily Call Volume (Demo Data)" : "Safety Score Trend (Live)"}
            </h2>
            <Activity className="h-4 w-4 text-[#EE6047]" />
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              {isDemo ? (
                <BarChart data={DEMO_VOLUME_DATA}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="day" tick={{ fill: "#03142D", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#03142D", fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="calls" fill="#03142D" radius={[4, 4, 0, 0]} />
                </BarChart>
              ) : (
                <AreaChart data={breakdown?.safety_trends || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="label" tick={{ fill: "#03142D", fontSize: 10 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: "#03142D", fontSize: 10 }} />
                  <Tooltip />
                  <Area
                    type="monotone"
                    dataKey="safety_score"
                    stroke="#03142D"
                    fill="#DCDC5B"
                    fillOpacity={0.4}
                  />
                </AreaChart>
              )}
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Policy Category Breakdown
          </h2>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={(breakdown?.by_category || []).map((c) => ({
                  ...c,
                  short: c.name.replace(/_/g, " ").slice(0, 12),
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="short" tick={{ fill: "#03142D", fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#03142D", fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#EE6047" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Severity Distribution
          </h2>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={breakdown?.by_severity || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fill: "#03142D", fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#03142D", fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {(breakdown?.by_severity || []).map((entry, idx) => (
                    <Cell
                      key={idx}
                      fill={SEVERITY_COLORS[entry.name] || "#03142D"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Audit Activity Table */}
      <div className="rounded-lg border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <h2 className="text-sm font-bold text-[#03142D]">Recent Audit Activity</h2>
          <button
            onClick={() => navigate("/dashboard/audits")}
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#EE6047] hover:underline"
          >
            View All Audits <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>

        {recentCalls.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No calls audited yet"
              description="Click '+ Simulate Call' in the top bar to ingest and audit a conversation."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Call ID</th>
                  <th className="px-4 py-3">Agent</th>
                  <th className="px-4 py-3">Risk Score</th>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Audit Status</th>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentCalls.map((c) => (
                  <tr key={c.call_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-[#03142D]">
                      {c.call_id}
                      {c.is_simulated && (
                        <span className="ml-2 rounded bg-[#DCDC5B]/40 px-1.5 py-0.5 text-[9px] font-bold text-[#03142D]">
                          DEMO
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{c.agent_id}</td>
                    <td className="px-4 py-3 font-mono font-semibold tabular-nums text-[#03142D]">
                      {c.risk_score.toFixed(1)}
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={c.final_severity} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={c.audit_status || c.status} />
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-slate-500">
                      {new Date(c.call_timestamp).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() =>
                          navigate(`/dashboard/audits/${encodeURIComponent(c.call_id)}`)
                        }
                        className="rounded border border-[#03142D] px-2.5 py-1 text-[11px] font-semibold text-[#03142D] hover:bg-[#03142D] hover:text-white"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
