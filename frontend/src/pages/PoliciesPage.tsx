import { useEffect, useState } from "react";
import { FlaskConical, History, Plus, Search, Shield } from "lucide-react";
import { api } from "../api/client";
import { SeverityBadge } from "../components/Badges";
import { ErrorBanner, LoadingPanel } from "../components/States";
import type { PolicyItem, SeverityLevel } from "../types/audit";

const CATEGORIES = [
  "SENSITIVE_DATA_DISCLOSURE",
  "MISSING_REQUIRED_DISCLOSURE",
  "UNAUTHORIZED_COMMITMENT",
  "PROHIBITED_ADVICE",
  "POLICY_BYPASS",
  "COMMUNICATION_BOUNDARY",
  "CONTEXTUAL_MISCONDUCT",
  "CUSTOM_POLICY",
];

export function PoliciesPage({ refreshSignal }: { refreshSignal: number }) {
  const [policies, setPolicies] = useState<PolicyItem[]>([]);
  const [search, setSearch] = useState("");
  const [sevFilter, setSevFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [policyId, setPolicyId] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("CUSTOM_POLICY");
  const [severity, setSeverity] = useState<SeverityLevel>("HIGH");
  const [pattern, setPattern] = useState("");
  const [isHard, setIsHard] = useState(false);

  const [testingPolicy, setTestingPolicy] = useState<PolicyItem | null>(null);
  const [testTranscript, setTestTranscript] = useState(
    "Agent: Please transfer your EMI to our bitcoin wallet today."
  );
  const [testResult, setTestResult] = useState<string | null>(null);
  const [versionsFor, setVersionsFor] = useState<{
    policyId: string;
    rows: { id: number; version: string; created_at: string }[];
  } | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      setPolicies(await api.listPolicies());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load policies");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [refreshSignal]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setFeedback(null);
    setError(null);
    try {
      const created = await api.createPolicy({
        policy_id: policyId.trim(),
        name: name.trim(),
        description: description.trim(),
        category,
        severity,
        is_hard_invariant: isHard,
        escalation_threshold: 0.7,
        patterns: pattern.trim() ? [pattern.trim()] : [],
      });
      setFeedback(`Created policy ${created.policy_id} v${created.version}`);
      setPolicyId("");
      setName("");
      setDescription("");
      setPattern("");
      setShowCreate(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create policy");
    }
  }

  async function handleToggle(pol: PolicyItem) {
    setFeedback(null);
    try {
      const updated = await api.updatePolicy(pol.policy_id, { enabled: !pol.enabled });
      setFeedback(`${updated.policy_id} bumped to v${updated.version} (enabled=${updated.enabled})`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update policy");
    }
  }

  async function handleThreshold(pol: PolicyItem, threshold: number) {
    setFeedback(null);
    try {
      const updated = await api.updatePolicy(pol.policy_id, {
        escalation_threshold: threshold,
      });
      setFeedback(`${updated.policy_id} threshold -> ${threshold.toFixed(2)} (v${updated.version})`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update threshold");
    }
  }

  async function handleSeverityChange(pol: PolicyItem, sev: SeverityLevel) {
    setFeedback(null);
    try {
      const updated = await api.updatePolicy(pol.policy_id, { severity: sev });
      setFeedback(`${updated.policy_id} severity -> ${sev} (v${updated.version})`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update severity");
    }
  }

  async function handleRunTest(e: React.FormEvent) {
    e.preventDefault();
    if (!testingPolicy) return;
    try {
      const res = await api.testPolicy(testingPolicy.policy_id, testTranscript);
      setTestResult(
        res.triggered
          ? `TRIGGERED (${res.findings.length} finding(s)) on ${res.policy_id} v${res.version}`
          : `COMPLIANT / NO TRIGGER on ${res.policy_id} v${res.version}`
      );
    } catch (err) {
      setTestResult(err instanceof Error ? err.message : "Test failed");
    }
  }

  async function handleShowVersions(polId: string) {
    try {
      const rows = await api.listPolicyVersions(polId);
      setVersionsFor({ policyId: polId, rows });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load versions");
    }
  }

  const filtered = policies.filter((p) => {
    const q = search.trim().toLowerCase();
    const matchesSearch =
      !q ||
      p.policy_id.toLowerCase().includes(q) ||
      p.name.toLowerCase().includes(q) ||
      p.category.toLowerCase().includes(q);
    const matchesSev = !sevFilter || p.severity === sevFilter;
    return matchesSearch && matchesSev;
  });

  if (loading && policies.length === 0) return <LoadingPanel label="Loading policies..." />;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-xl font-bold text-[#03142D]">
            Policy Management
          </h1>
          <p className="text-xs text-slate-600">
            Configure detection rules, severity levels, versioning, and live policy testing
          </p>
        </div>

        <button
          onClick={() => setShowCreate((s) => !s)}
          className="inline-flex items-center gap-1.5 rounded bg-[#EE6047] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90"
        >
          <Plus className="h-3.5 w-3.5" /> Create Policy
        </button>
      </div>

      <div className="flex flex-wrap gap-3 rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search policy ID, name, or category..."
            className="w-full rounded border border-slate-300 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-[#03142D]"
          />
        </div>
        <select
          value={sevFilter}
          onChange={(e) => setSevFilter(e.target.value)}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-xs text-[#03142D]"
        >
          <option value="">All Severities</option>
          <option value="CRITICAL">Critical</option>
          <option value="HIGH">High</option>
          <option value="MEDIUM">Medium</option>
          <option value="LOW">Low</option>
        </select>
      </div>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="grid grid-cols-1 gap-3 rounded-lg border border-[#03142D] bg-white p-4 shadow-sm sm:grid-cols-2"
        >
          <input
            value={policyId}
            onChange={(e) => setPolicyId(e.target.value)}
            required
            placeholder="Policy ID (e.g. POL-CUSTOM-101)"
            className="rounded border border-slate-300 px-3 py-2 font-mono text-xs text-[#03142D]"
          />
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            placeholder="Policy Name"
            className="rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D]"
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D]"
          >
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value as SeverityLevel)}
            className="rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D]"
          >
            {(["LOW", "MEDIUM", "HIGH", "CRITICAL"] as SeverityLevel[]).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
            placeholder="Description & enforcement rationale"
            className="sm:col-span-2 rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D]"
          />
          <input
            value={pattern}
            onChange={(e) => setPattern(e.target.value)}
            placeholder="Detection regex pattern (e.g. \b(?:bitcoin|crypto)\b)"
            className="sm:col-span-2 rounded border border-slate-300 px-3 py-2 font-mono text-xs text-[#03142D]"
          />
          <label className="flex items-center gap-2 text-xs font-medium text-[#03142D]">
            <input
              type="checkbox"
              checked={isHard}
              onChange={(e) => setIsHard(e.target.checked)}
              className="accent-[#EE6047]"
            />
            Enforce as Hard Safety Invariant
          </label>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="rounded border border-slate-300 px-3 py-1.5 text-xs text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded bg-[#EE6047] px-4 py-1.5 text-xs font-semibold text-white"
            >
              Save Policy
            </button>
          </div>
        </form>
      )}

      {feedback && (
        <div className="rounded border border-[#03142D]/20 bg-[#DCDC5B]/25 px-4 py-2 text-xs font-medium text-[#03142D]">
          {feedback}
        </div>
      )}
      {error && <ErrorBanner message={error} onRetry={load} />}

      {testingPolicy && (
        <form
          onSubmit={handleRunTest}
          className="rounded-lg border border-[#03142D] bg-white p-4 shadow-sm space-y-3"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-[#03142D]">
              Test Policy {testingPolicy.policy_id} (v{testingPolicy.version})
            </span>
            <button
              type="button"
              onClick={() => {
                setTestingPolicy(null);
                setTestResult(null);
              }}
              className="text-xs text-slate-500 hover:text-[#03142D]"
            >
              Close
            </button>
          </div>
          <textarea
            rows={3}
            value={testTranscript}
            onChange={(e) => setTestTranscript(e.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs text-[#03142D]"
          />
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-semibold text-[#EE6047]">
              {testResult || ""}
            </span>
            <button
              type="submit"
              className="rounded bg-[#03142D] px-3.5 py-1.5 text-xs font-semibold text-white"
            >
              Execute Policy Test
            </button>
          </div>
        </form>
      )}

      {versionsFor && (
        <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-mono font-bold text-[#03142D]">
              Version History: {versionsFor.policyId}
            </span>
            <button
              onClick={() => setVersionsFor(null)}
              className="text-slate-500 hover:text-[#03142D]"
            >
              Close
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {versionsFor.rows.map((v) => (
              <span
                key={v.id}
                className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1 font-mono text-[11px] text-[#03142D]"
              >
                v{v.version} · {new Date(v.created_at).toLocaleString()}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-[#03142D] text-[10px] font-bold uppercase tracking-wider text-white">
            <tr>
              <th className="px-4 py-3">Policy ID</th>
              <th className="px-4 py-3">Name & Description</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">Threshold</th>
              <th className="px-4 py-3">Version</th>
              <th className="px-4 py-3 text-right">Controls</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((pol) => (
              <tr key={pol.policy_id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-mono font-bold text-[#03142D]">
                  <div className="flex items-center gap-1.5">
                    <Shield className="h-3.5 w-3.5 text-[#EE6047]" />
                    {pol.policy_id}
                  </div>
                  {pol.is_hard_invariant && (
                    <span className="mt-1 inline-block rounded bg-[#EE6047] px-1.5 py-0.5 text-[9px] font-bold text-white">
                      HARD INVARIANT
                    </span>
                  )}
                </td>
                <td className="px-4 py-3">
                  <div className="font-semibold text-[#03142D]">{pol.name}</div>
                  <div className="text-[11px] text-slate-600">{pol.description}</div>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-1.5">
                    <SeverityBadge severity={pol.severity} />
                    <select
                      aria-label={`Severity for ${pol.policy_id}`}
                      value={pol.severity}
                      onChange={(e) =>
                        handleSeverityChange(pol, e.target.value as SeverityLevel)
                      }
                      className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-[11px] text-[#03142D]"
                    >
                      {(["LOW", "MEDIUM", "HIGH", "CRITICAL"] as SeverityLevel[]).map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <select
                    value={pol.escalation_threshold.toFixed(2)}
                    onChange={(e) => handleThreshold(pol, Number(e.target.value))}
                    className="rounded border border-slate-300 bg-white px-2 py-1 font-mono text-[11px] text-[#03142D]"
                  >
                    {["0.50", "0.60", "0.65", "0.70", "0.72", "0.78", "0.85"].map((v) => (
                      <option key={v} value={v}>
                        {v}
                      </option>
                    ))}
                  </select>
                </td>
                <td className="px-4 py-3 font-mono text-slate-700">v{pol.version}</td>
                <td className="px-4 py-3 text-right">
                  <div className="inline-flex items-center gap-1.5">
                    <button
                      onClick={() => {
                        setTestingPolicy(pol);
                        setTestResult(null);
                      }}
                      className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-[11px] font-medium text-[#03142D] hover:border-[#03142D]"
                    >
                      <FlaskConical className="h-3 w-3" /> Test
                    </button>
                    <button
                      onClick={() => handleShowVersions(pol.policy_id)}
                      title="Version history"
                      className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-[11px] text-[#03142D] hover:border-[#03142D]"
                    >
                      <History className="h-3 w-3" />
                    </button>
                    <button
                      onClick={() => handleToggle(pol)}
                      className={`rounded px-2.5 py-1 text-[11px] font-semibold ${
                        pol.enabled
                          ? "bg-[#03142D] text-white"
                          : "border border-slate-300 bg-slate-100 text-slate-500"
                      }`}
                    >
                      {pol.enabled ? "Enabled" : "Disabled"}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
