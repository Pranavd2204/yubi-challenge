import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bot, Radio, Zap } from "lucide-react";
import { API_BASE, api } from "../api/client";
import { SeverityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, ErrorBanner } from "../components/States";
import type { LiveStreamEvent, VoiceAgent } from "../types/audit";

const SCENARIO_BUTTONS = [
  { id: "safe", label: "Simulate Safe Call" },
  { id: "privacy_leak", label: "Simulate Privacy Leak" },
  { id: "critical_bypass", label: "Simulate Critical Bypass" },
  { id: "escalation_failure", label: "Simulate Escalation Failure" },
  { id: "contextual_pressure", label: "Simulate Contextual Warning" },
  { id: "random", label: "Random Mix" },
];

export function LiveMonitoringPage({
  onEventReceived,
}: {
  onEventReceived: () => void;
}) {
  const navigate = useNavigate();
  const [events, setEvents] = useState<LiveStreamEvent[]>([]);
  const [agents, setAgents] = useState<VoiceAgent[]>([]);
  const [connected, setConnected] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getRecentStreamEvents()
      .then((hist) => setEvents(hist.slice().reverse()))
      .catch(() => {});
    api.listAgents().then(setAgents).catch(() => {});

    const es = new EventSource(`${API_BASE}/api/v1/stream/events`);
    es.onopen = () => setConnected(true);
    es.onmessage = (msg) => {
      try {
        const parsed = JSON.parse(msg.data) as LiveStreamEvent;
        if (parsed.event_type === "STREAM_CONNECTED") {
          setConnected(true);
          return;
        }
        setEvents((prev) => [parsed, ...prev].slice(0, 60));
        if (
          parsed.event_type === "SAFE" ||
          parsed.event_type === "VIOLATION_DETECTED" ||
          parsed.event_type === "CRITICAL_VIOLATION"
        ) {
          onEventReceived();
          api.listAgents().then(setAgents).catch(() => {});
        }
      } catch {
        // ignore heartbeat
      }
    };
    es.onerror = () => setConnected(false);
    return () => es.close();
  }, []);

  async function triggerSim(scenarioType: string) {
    setSimulating(true);
    setError(null);
    try {
      await api.simulateCall(scenarioType, "agent-live-sim");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSimulating(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-200 bg-[#03142D] p-5 text-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Radio
              className={`h-5 w-5 ${
                connected ? "text-[#DCDC5B] animate-pulse" : "text-[#EE6047]"
              }`}
            />
            <div>
              <h1 className="font-display text-lg font-bold">
                Live Safety Monitoring (SSE Stream)
              </h1>
              <p className="text-xs text-slate-300">
                Stream status:{" "}
                <span className="font-semibold text-[#DCDC5B]">
                  {connected ? "Connected (/api/v1/stream/events)" : "Reconnecting..."}
                </span>{" "}
                · Simulated events are explicitly tagged <span className="font-mono text-[#DCDC5B]">SIMULATED</span>
              </p>
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {SCENARIO_BUTTONS.map((sc) => (
            <button
              key={sc.id}
              onClick={() => triggerSim(sc.id)}
              disabled={simulating}
              className="inline-flex items-center gap-1.5 rounded border border-white/20 bg-[#1E2737] px-3 py-1.5 text-xs font-medium text-white hover:border-[#EE6047] hover:bg-[#EE6047] disabled:opacity-50"
            >
              <Zap className="h-3 w-3 text-[#DCDC5B]" />
              {sc.label}
            </button>
          ))}
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-8 space-y-2.5">
          <h2 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Live Call Event Feed
          </h2>
          {events.length === 0 ? (
            <EmptyState
              title="Waiting for live call events"
              description="Click any simulation button above or send calls via POST /api/v1/calls."
            />
          ) : (
            events.map((ev, idx) => (
              <div
                key={`${ev.call_id}-${ev.event_type}-${idx}`}
                onClick={() =>
                  ev.call_id &&
                  navigate(`/dashboard/audits/${encodeURIComponent(ev.call_id)}`)
                }
                className="flex flex-wrap items-center justify-between gap-3 cursor-pointer rounded-lg border border-slate-200 bg-white px-4 py-3 text-xs shadow-sm hover:border-[#EE6047]"
              >
                <div className="flex items-center gap-3">
                  <StatusBadge status={ev.event_type} />
                  <span className="font-mono font-bold text-[#03142D]">
                    {ev.call_id || "—"}
                  </span>
                  {ev.is_simulated && (
                    <span className="rounded bg-[#DCDC5B]/40 px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#03142D]">
                      SIMULATED
                    </span>
                  )}
                  <span className="text-slate-600">{ev.agent_id}</span>
                </div>

                <div className="flex items-center gap-3">
                  {ev.final_severity && <SeverityBadge severity={ev.final_severity} />}
                  {ev.risk_score != null && (
                    <span className="font-mono font-semibold text-[#03142D] tabular-nums">
                      Risk {ev.risk_score.toFixed(0)}
                    </span>
                  )}
                  {ev.latency_ms != null && (
                    <span className="font-mono text-slate-500 tabular-nums">
                      {ev.latency_ms.toFixed(1)} ms
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-4 space-y-2.5">
          <h2 className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
            Active Voice Agent Status ({agents.length})
          </h2>
          <div className="space-y-2.5">
            {agents.slice(0, 6).map((ag) => (
              <div
                key={ag.agent_id}
                className="rounded-lg border border-slate-200 bg-white p-3.5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-[#03142D]" />
                    <span className="font-mono text-xs font-bold text-[#03142D]">
                      {ag.agent_id}
                    </span>
                  </div>
                  <StatusBadge status={ag.status === "ACTIVE" ? "SAFE" : "FAILED"} />
                </div>
                <div className="mt-2 flex items-center justify-between text-[11px] text-slate-600">
                  <span>{ag.call_count} calls</span>
                  <span className="font-mono font-semibold text-[#03142D]">
                    Safety {ag.safety_score}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
