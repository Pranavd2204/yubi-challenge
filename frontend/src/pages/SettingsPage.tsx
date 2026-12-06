import { useEffect, useState } from "react";
import { Bot, Cpu, Database, Plus, Server, UserCheck } from "lucide-react";
import { api, getOperatorSession } from "../api/client";
import { StatusBadge } from "../components/Badges";
import { MetricCard } from "../components/MetricCard";
import { ErrorBanner, LoadingPanel } from "../components/States";
import type { SystemHealth, VoiceAgent } from "../types/audit";

export function SettingsPage({
  onOpenAuth,
  refreshSignal,
}: {
  onOpenAuth: () => void;
  refreshSignal: number;
}) {
  const session = getOperatorSession();
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [agents, setAgents] = useState<VoiceAgent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showAddAgent, setShowAddAgent] = useState(false);
  const [agentId, setAgentId] = useState("");
  const [agentName, setAgentName] = useState("");
  const [agentEnv, setAgentEnv] = useState("production");

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [h, a] = await Promise.all([api.getSystemHealth(), api.listAgents()]);
      setHealth(h);
      setAgents(a);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings & health");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [refreshSignal]);

  async function handleCreateAgent(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.createAgent({
        agent_id: agentId.trim(),
        name: agentName.trim(),
        version: "1.0.0",
        environment: agentEnv,
        description: "Registered in Settings",
        policy_ids: [],
      });
      setAgentId("");
      setAgentName("");
      setShowAddAgent(false);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to register agent");
    }
  }

  async function toggleAgent(ag: VoiceAgent) {
    try {
      await api.updateAgent(ag.agent_id, {
        status: ag.status === "ACTIVE" ? "DISABLED" : "ACTIVE",
      });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update agent");
    }
  }

  if (loading && !health) return <LoadingPanel />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-xl font-bold text-[#03142D]">
          Settings, Agents & System Health
        </h1>
        <p className="text-xs text-slate-600">
          Organization session, RBAC access, registered voice agents, and infrastructure telemetry
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* Organization & Session */}
      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <UserCheck className="h-4 w-4 text-[#EE6047]" />
            <h2 className="text-sm font-bold text-[#03142D]">Organization & Auth Session</h2>
          </div>
          <button
            onClick={onOpenAuth}
            className="rounded bg-[#EE6047] px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            Switch Account / Sign In
          </button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4 text-xs">
          <div className="rounded border border-slate-200 bg-slate-50 p-3">
            <div className="text-[10px] font-semibold uppercase text-slate-500">Organization</div>
            <div className="mt-1 font-bold text-[#03142D]">{session.orgName}</div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-3">
            <div className="text-[10px] font-semibold uppercase text-slate-500">User & Role</div>
            <div className="mt-1 font-bold text-[#03142D]">
              {session.name} ({session.role})
            </div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-3">
            <div className="text-[10px] font-semibold uppercase text-slate-500">Email</div>
            <div className="mt-1 font-mono text-[#03142D]">{session.email}</div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-3">
            <div className="text-[10px] font-semibold uppercase text-slate-500">Auth Mode</div>
            <div className="mt-1 font-mono font-semibold text-[#03142D]">
              {session.accessToken ? "Bearer JWT" : session.apiKey ? "X-API-Key" : "Demo Open"}
            </div>
          </div>
        </div>
      </div>

      {/* System Health */}
      {health && (
        <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <MetricCard
            label="API & Database"
            value={health.database_ok ? "HEALTHY" : "DEGRADED"}
            sublabel={`Redis: ${health.redis_ok ? "Connected" : "Eager Mode"}`}
            icon={<Database className="h-4 w-4" />}
          />
          <MetricCard
            label="Queue Backlog"
            value={health.queue_depth}
            sublabel={`${health.processing_count} evaluating`}
            icon={<Server className="h-4 w-4" />}
          />
          <MetricCard
            label="Active Workers"
            value={health.worker_count}
            sublabel={`AI: ${health.ai_provider_mode}`}
            accent="navy"
            icon={<Cpu className="h-4 w-4" />}
          />
          <MetricCard
            label="Error Rate"
            value={`${(health.error_rate * 100).toFixed(2)}%`}
            sublabel={`${health.failed_count} failed jobs`}
            accent={health.error_rate > 0 ? "coral" : "default"}
          />
        </div>
      )}

      {/* Voice Agent Registry */}
      <div className="rounded-lg border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-[#03142D]" />
            <h2 className="text-sm font-bold text-[#03142D]">
              Voice Agent Registry ({agents.length})
            </h2>
          </div>
          <button
            onClick={() => setShowAddAgent((s) => !s)}
            className="inline-flex items-center gap-1 rounded bg-[#03142D] px-3 py-1.5 text-xs font-semibold text-white"
          >
            <Plus className="h-3.5 w-3.5" /> Register Agent
          </button>
        </div>

        {showAddAgent && (
          <form onSubmit={handleCreateAgent} className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <input
              value={agentId}
              onChange={(e) => setAgentId(e.target.value)}
              required
              placeholder="Agent ID"
              className="rounded border border-slate-300 px-3 py-2 font-mono text-xs"
            />
            <input
              value={agentName}
              onChange={(e) => setAgentName(e.target.value)}
              required
              placeholder="Agent Name"
              className="rounded border border-slate-300 px-3 py-2 text-xs"
            />
            <select
              value={agentEnv}
              onChange={(e) => setAgentEnv(e.target.value)}
              className="rounded border border-slate-300 px-3 py-2 text-xs"
            >
              <option value="production">production</option>
              <option value="staging">staging</option>
              <option value="simulation">simulation</option>
            </select>
            <button
              type="submit"
              className="rounded bg-[#EE6047] px-4 py-2 text-xs font-semibold text-white"
            >
              Add Agent
            </button>
          </form>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[10px] font-bold uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2.5">Agent ID</th>
                <th className="px-3 py-2.5">Environment</th>
                <th className="px-3 py-2.5">Calls</th>
                <th className="px-3 py-2.5">Safety Score</th>
                <th className="px-3 py-2.5">Status</th>
                <th className="px-3 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {agents.map((ag) => (
                <tr key={ag.agent_id}>
                  <td className="px-3 py-2.5 font-mono font-semibold text-[#03142D]">
                    {ag.agent_id}
                  </td>
                  <td className="px-3 py-2.5 text-slate-600">{ag.environment}</td>
                  <td className="px-3 py-2.5 font-mono">{ag.call_count}</td>
                  <td className="px-3 py-2.5 font-mono font-bold text-[#03142D]">
                    {ag.safety_score}%
                  </td>
                  <td className="px-3 py-2.5">
                    <StatusBadge status={ag.status === "ACTIVE" ? "SAFE" : "FAILED"} />
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    <button
                      onClick={() => toggleAgent(ag)}
                      className="rounded border border-slate-300 px-2.5 py-1 text-[11px] font-semibold text-[#03142D]"
                    >
                      {ag.status === "ACTIVE" ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
