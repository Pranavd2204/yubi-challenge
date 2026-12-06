import { useEffect, useState } from "react";
import { Download } from "lucide-react";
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
import { MetricCard } from "../components/MetricCard";
import { ErrorBanner, LoadingPanel } from "../components/States";
import type { AnalyticsBreakdown, OverviewMetrics } from "../types/audit";

const BAR_PALETTE = ["#03142D", "#EE6047", "#DCDC5B", "#1E2737", "#475569"];

export function AnalyticsPage({ refreshSignal }: { refreshSignal: number }) {
  const [breakdown, setBreakdown] = useState<AnalyticsBreakdown | null>(null);
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [b, ov] = await Promise.all([api.getBreakdown(), api.getOverview()]);
      setBreakdown(b);
      setOverview(ov);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [refreshSignal]);

  async function handleExportCsv() {
    setExporting(true);
    try {
      await api.exportCsv();
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV export failed");
    } finally {
      setExporting(false);
    }
  }

  if (loading && !breakdown) return <LoadingPanel />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!breakdown) return null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-bold text-[#03142D]">
            Safety Analytics & Compliance Reports
          </h1>
          <p className="text-xs text-slate-600">
            Live violation trends, agent comparisons, latency percentiles, and CSV exports
          </p>
        </div>

        <button
          onClick={handleExportCsv}
          disabled={exporting}
          className="inline-flex items-center gap-2 rounded bg-[#03142D] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5 text-[#DCDC5B]" />
          {exporting ? "Exporting..." : "Export CSV Report"}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          label="False-Positive Rate"
          value={`${(breakdown.false_positive_rate * 100).toFixed(2)}%`}
          sublabel="Dismissed / total findings"
        />
        <MetricCard
          label="Evaluation Failure Rate"
          value={`${(breakdown.evaluation_failure_rate * 100).toFixed(2)}%`}
          sublabel="Terminal worker failures"
          accent={breakdown.evaluation_failure_rate > 0 ? "coral" : "default"}
        />
        <MetricCard
          label="Manual Review Rate"
          value={`${(breakdown.manual_review_rate * 100).toFixed(2)}%`}
          sublabel="Uncertain findings routed"
          accent="yellow"
        />
        <MetricCard
          label="Latency P50 / P95 / P99"
          value={`${overview?.p95_latency_ms ?? 0} ms`}
          sublabel={`P50 ${overview?.p50_latency_ms ?? 0} · P99 ${overview?.p99_latency_ms ?? 0} ms`}
          accent="navy"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Compliance & Risk Score Trend
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={breakdown.safety_trends}>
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
                <Area
                  type="monotone"
                  dataKey="risk_score"
                  stroke="#EE6047"
                  fill="#EE6047"
                  fillOpacity={0.18}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Violation Distribution by Category
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={breakdown.by_category.map((d) => ({
                  ...d,
                  shortName: d.name.replace(/_/g, " ").slice(0, 14),
                }))}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="shortName" tick={{ fill: "#03142D", fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#03142D", fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {breakdown.by_category.map((_, idx) => (
                    <Cell key={idx} fill={BAR_PALETTE[idx % BAR_PALETTE.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Agent Safety Comparisons
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={breakdown.by_agent}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="agent_id" tick={{ fill: "#03142D", fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#03142D", fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="safety_score" fill="#03142D" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Evaluation Latency Histogram
          </h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={breakdown.latency_histogram}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="bucket" tick={{ fill: "#03142D", fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#03142D", fontSize: 10 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#EE6047" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
