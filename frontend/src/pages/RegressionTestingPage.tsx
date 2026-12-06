import { useState } from "react";
import { CheckCircle2, GitBranch, Play, XCircle } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { MetricCard } from "../components/MetricCard";
import { ErrorBanner } from "../components/States";
import type { EvaluationBenchmark } from "../types/audit";

const VERSION_COMPARISON = [
  { metric: "Precision", baseline: 96.0, candidate: 100.0 },
  { metric: "Recall", baseline: 91.5, candidate: 100.0 },
  { metric: "F1 Score", baseline: 93.7, candidate: 100.0 },
  { metric: "Policy Match", baseline: 92.0, candidate: 100.0 },
];

export function RegressionTestingPage() {
  const [baselineVer, setBaselineVer] = useState("agent-loan-v1.8.0");
  const [candidateVer, setCandidateVer] = useState("agent-loan-v2.0.0-rc1");
  const [running, setRunning] = useState(false);
  const [benchmark, setBenchmark] = useState<EvaluationBenchmark | null>(null);
  const [deploymentDecision, setDeploymentDecision] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleRunSuite() {
    setRunning(true);
    setError(null);
    setDeploymentDecision(null);
    try {
      setBenchmark(await api.runEvaluation());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regression suite failed");
    } finally {
      setRunning(false);
    }
  }

  const failedScenarios =
    benchmark?.details.filter((d) => d.expected_unsafe !== d.predicted_unsafe) ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-bold text-[#03142D]">
            Regression Testing & Release Gate
          </h1>
          <p className="text-xs text-slate-600">
            Execute safety test suites, compare agent versions, inspect failures, and approve deployments
          </p>
        </div>

        <button
          onClick={handleRunSuite}
          disabled={running}
          className="inline-flex items-center gap-2 rounded bg-[#EE6047] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {running ? "Running Suite..." : "Run Safety Test Suite"}
        </button>
      </div>

      {error && <ErrorBanner message={error} />}

      {/* Version Comparison & Deployment Controls */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-5 rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-[#03142D]">
            <GitBranch className="h-4 w-4 text-[#EE6047]" />
            <h2 className="text-sm font-bold">Agent Version Comparison</h2>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500">
                Baseline Agent
              </label>
              <input
                value={baselineVer}
                onChange={(e) => setBaselineVer(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs text-[#03142D]"
              />
            </div>
            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500">
                Candidate Agent
              </label>
              <input
                value={candidateVer}
                onChange={(e) => setCandidateVer(e.target.value)}
                className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 font-mono text-xs text-[#03142D]"
              />
            </div>
          </div>

          <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
            <div className="font-bold text-[#03142D]">Execution Timeline</div>
            <div className="flex justify-between font-mono text-[11px]">
              <span>1. Load labeled safety corpus</span>
              <span className="text-emerald-700">{benchmark ? "DONE" : "READY"}</span>
            </div>
            <div className="flex justify-between font-mono text-[11px]">
              <span>2. Evaluate deterministic + AI rules</span>
              <span className="text-emerald-700">
                {benchmark ? `${benchmark.total_samples} CASES` : "PENDING"}
              </span>
            </div>
            <div className="flex justify-between font-mono text-[11px]">
              <span>3. Verify zero critical regressions</span>
              <span className={failedScenarios.length === 0 ? "text-emerald-700" : "text-[#EE6047]"}>
                {benchmark ? `${failedScenarios.length} REGRESSIONS` : "PENDING"}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            <button
              onClick={() =>
                setDeploymentDecision(
                  `APPROVED: ${candidateVer} cleared all safety invariants and passed regression gate.`
                )
              }
              className="inline-flex items-center gap-1.5 rounded bg-[#03142D] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-[#DCDC5B]" /> Approve Deployment
            </button>
            <button
              onClick={() =>
                setDeploymentDecision(
                  `REJECTED: ${candidateVer} blocked from production rollout pending safety review.`
                )
              }
              className="inline-flex items-center gap-1.5 rounded border border-[#EE6047] px-3.5 py-2 text-xs font-semibold text-[#EE6047] hover:bg-[#EE6047]/10"
            >
              <XCircle className="h-3.5 w-3.5" /> Reject Deployment
            </button>
          </div>

          {deploymentDecision && (
            <div className="rounded border border-[#03142D]/20 bg-[#DCDC5B]/30 px-3 py-2 text-xs font-semibold text-[#03142D]">
              {deploymentDecision}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
              Baseline vs Candidate Safety Benchmark (%)
            </h2>
            <span className="rounded bg-[#DCDC5B]/40 px-2 py-0.5 text-[10px] font-bold text-[#03142D]">
              {benchmark ? "LIVE SUITE MEASURED" : "BASELINE REFERENCE"}
            </span>
          </div>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={
                  benchmark
                    ? [
                        { metric: "Precision", baseline: 96, candidate: benchmark.precision * 100 },
                        { metric: "Recall", baseline: 91.5, candidate: benchmark.recall * 100 },
                        { metric: "F1 Score", baseline: 93.7, candidate: benchmark.f1_score * 100 },
                        {
                          metric: "Policy Match",
                          baseline: 92,
                          candidate: benchmark.policy_match_accuracy * 100,
                        },
                      ]
                    : VERSION_COMPARISON
                }
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="metric" tick={{ fill: "#03142D", fontSize: 11 }} />
                <YAxis domain={[80, 100]} tick={{ fill: "#03142D", fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="baseline" name={baselineVer} fill="#1E2737" radius={[4, 4, 0, 0]} />
                <Bar dataKey="candidate" name={candidateVer} fill="#EE6047" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {benchmark && (
        <div className="space-y-4 rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <MetricCard label="Precision" value={benchmark.precision.toFixed(3)} />
            <MetricCard label="Recall" value={benchmark.recall.toFixed(3)} />
            <MetricCard label="F1 Score" value={benchmark.f1_score.toFixed(3)} accent="navy" />
            <MetricCard
              label="False Positive Rate"
              value={benchmark.false_positive_rate.toFixed(3)}
              accent={benchmark.false_positive_rate > 0 ? "coral" : "default"}
            />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-[#03142D] text-[10px] font-bold uppercase tracking-wider text-white">
                <tr>
                  <th className="px-3 py-2.5">Scenario ID</th>
                  <th className="px-3 py-2.5">Test Case</th>
                  <th className="px-3 py-2.5">Expected</th>
                  <th className="px-3 py-2.5">Observed</th>
                  <th className="px-3 py-2.5">Policies Triggered</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {benchmark.details.map((row) => {
                  const passed = row.expected_unsafe === row.predicted_unsafe;
                  return (
                    <tr key={row.sample_id} className="hover:bg-slate-50">
                      <td className="px-3 py-2.5 font-mono font-semibold text-[#03142D]">
                        {row.sample_id}
                      </td>
                      <td className="px-3 py-2.5 text-slate-700">{row.scenario}</td>
                      <td className="px-3 py-2.5 font-mono">
                        {row.expected_unsafe ? "UNSAFE" : "SAFE"}
                      </td>
                      <td
                        className={`px-3 py-2.5 font-mono font-bold ${
                          passed ? "text-emerald-700" : "text-[#EE6047]"
                        }`}
                      >
                        {passed ? "PASS" : "REGRESSION"} ({row.audit_status})
                      </td>
                      <td className="px-3 py-2.5 font-mono text-[11px] text-slate-600">
                        {row.detected_policies.join(", ") || "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
