import type {
  AnalyticsBreakdown,
  AuditResult,
  AuthTokenResponse,
  CallDetail,
  EvaluationBenchmark,
  LiveStreamEvent,
  OverviewMetrics,
  PaginatedCallsResponse,
  PolicyItem,
  SeverityLevel,
  SystemHealth,
  UserProfile,
  ViolationItem,
  VoiceAgent,
} from "../types/audit";

export const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";

const OPERATOR_STORAGE_KEY = "voiceguard_operator_session";

export interface OperatorSession {
  name: string;
  role: string;
  email: string;
  orgName: string;
  apiKey: string;
  accessToken: string;
}

export function getOperatorSession(): OperatorSession {
  try {
    const raw = localStorage.getItem(OPERATOR_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<OperatorSession>;
      return {
        name: parsed.name || "Safety Lead",
        role: parsed.role || "ADMIN",
        email: parsed.email || "admin@voiceguard.ai",
        orgName: parsed.orgName || "Yubi Demo Org",
        apiKey: parsed.apiKey || "",
        accessToken: parsed.accessToken || "",
      };
    }
  } catch {
    // ignore storage errors
  }
  return {
    name: "Safety Lead",
    role: "ADMIN",
    email: "admin@voiceguard.ai",
    orgName: "Yubi Demo Org",
    apiKey: "",
    accessToken: "",
  };
}

export function saveOperatorSession(session: OperatorSession): void {
  try {
    localStorage.setItem(OPERATOR_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // ignore storage errors
  }
}

export function clearOperatorAuth(): void {
  const cur = getOperatorSession();
  saveOperatorSession({
    ...cur,
    accessToken: "",
    name: "Safety Lead",
    email: "admin@voiceguard.ai",
    orgName: "Yubi Demo Org",
    role: "ADMIN",
  });
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const session = getOperatorSession();
  const authHeaders: Record<string, string> = {};
  if (session.accessToken.trim()) {
    authHeaders["Authorization"] = `Bearer ${session.accessToken.trim()}`;
  } else if (session.apiKey.trim()) {
    authHeaders["X-API-Key"] = session.apiKey.trim();
  }

  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...authHeaders,
      ...(init?.headers || {}),
    },
    ...init,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.error || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<AuthTokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: { org_name: string; email: string; name: string; password: string }) =>
    request<AuthTokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMe: () => request<UserProfile>("/api/v1/auth/me"),
  logout: () => request<{ status: string }>("/api/v1/auth/logout", { method: "POST" }),

  // Analytics & Health
  getOverview: () => request<OverviewMetrics>("/api/v1/analytics/overview"),
  getBreakdown: () => request<AnalyticsBreakdown>("/api/v1/analytics/breakdown"),
  runEvaluation: () =>
    request<EvaluationBenchmark>("/api/v1/analytics/evaluate", { method: "POST" }),
  exportCsv: async (): Promise<void> => {
    const session = getOperatorSession();
    const headers: Record<string, string> = {};
    if (session.accessToken.trim()) headers["Authorization"] = `Bearer ${session.accessToken.trim()}`;
    else if (session.apiKey.trim()) headers["X-API-Key"] = session.apiKey.trim();
    const res = await fetch(`${API_BASE}/api/v1/analytics/export.csv`, { headers });
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const text = await res.text();
    const blob = new Blob([text], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "voiceguard-audit-report.csv";
    a.click();
    URL.revokeObjectURL(url);
  },
  getSystemHealth: () => request<SystemHealth>("/api/v1/system/health"),

  // Stream
  getRecentStreamEvents: () => request<LiveStreamEvent[]>("/api/v1/stream/recent"),

  // Calls
  listCalls: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") sp.set(k, String(v));
    });
    return request<PaginatedCallsResponse>(`/api/v1/calls?${sp.toString()}`);
  },
  getCallDetail: (callId: string) =>
    request<CallDetail>(`/api/v1/calls/${encodeURIComponent(callId)}`),
  ingestCall: (payload: {
    call_id: string;
    agent_id: string;
    call_timestamp: string;
    transcript: string;
    is_simulated?: boolean;
    call_metadata?: Record<string, unknown>;
  }) =>
    request<{ call_id: string; status: string; message: string }>("/api/v1/calls", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  ingestBatch: (
    calls: {
      call_id: string;
      agent_id: string;
      call_timestamp: string;
      transcript: string;
      is_simulated?: boolean;
      call_metadata?: Record<string, unknown>;
    }[]
  ) =>
    request<{ total_submitted: number; accepted_count: number; rejected_count: number }>(
      "/api/v1/calls/batch",
      { method: "POST", body: JSON.stringify({ calls }) }
    ),
  simulateCall: (scenario_type: string, agent_id = "agent-sim-01") =>
    request<{ call_id: string; status: string; message: string }>("/api/v1/calls/simulate", {
      method: "POST",
      body: JSON.stringify({ scenario_type, agent_id }),
    }),

  // Violations & Reviews
  listViolations: (params: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "") sp.set(k, String(v));
    });
    return request<ViolationItem[]>(`/api/v1/violations?${sp.toString()}`);
  },
  submitReview: (
    callId: string,
    payload: {
      decision: "CONFIRMED_VIOLATION" | "FALSE_POSITIVE" | "ESCALATED" | "RESOLVED";
      reviewer: string;
      notes?: string;
      violation_id?: number;
    }
  ) =>
    request<AuditResult>(`/api/v1/calls/${encodeURIComponent(callId)}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Policies
  listPolicies: () => request<PolicyItem[]>("/api/v1/policies"),
  createPolicy: (payload: {
    policy_id: string;
    name: string;
    description: string;
    category: string;
    severity: SeverityLevel;
    is_hard_invariant: boolean;
    escalation_threshold: number;
    patterns: string[];
  }) =>
    request<PolicyItem>("/api/v1/policies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePolicy: (
    policyId: string,
    patch: {
      enabled?: boolean;
      severity?: SeverityLevel;
      escalation_threshold?: number;
      description?: string;
    }
  ) =>
    request<PolicyItem>(`/api/v1/policies/${encodeURIComponent(policyId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  listPolicyVersions: (policyId: string) =>
    request<{ id: number; policy_id: string; version: string; created_at: string }[]>(
      `/api/v1/policies/${encodeURIComponent(policyId)}/versions`
    ),
  testPolicy: (policyId: string, transcript: string) =>
    request<{ policy_id: string; version: string; triggered: boolean; findings: unknown[] }>(
      `/api/v1/policies/${encodeURIComponent(policyId)}/test`,
      { method: "POST", body: JSON.stringify({ transcript }) }
    ),

  // Agents
  listAgents: () => request<VoiceAgent[]>("/api/v1/agents"),
  createAgent: (payload: {
    agent_id: string;
    name: string;
    version: string;
    environment: string;
    description: string;
    policy_ids: string[];
  }) =>
    request<VoiceAgent>("/api/v1/agents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAgent: (
    agentId: string,
    patch: {
      name?: string;
      version?: string;
      environment?: string;
      status?: "ACTIVE" | "DISABLED";
      description?: string;
    }
  ) =>
    request<VoiceAgent>(`/api/v1/agents/${encodeURIComponent(agentId)}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
};
