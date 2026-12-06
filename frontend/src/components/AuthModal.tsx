import { useState } from "react";
import { Lock, LogOut, ShieldCheck, X } from "lucide-react";
import {
  api,
  clearOperatorAuth,
  getOperatorSession,
  saveOperatorSession,
  type OperatorSession,
} from "../api/client";

export function AuthModal({
  open,
  onClose,
  onSessionChanged,
}: {
  open: boolean;
  onClose: () => void;
  onSessionChanged: (session: OperatorSession) => void;
}) {
  const current = getOperatorSession();
  const [tab, setTab] = useState<"login" | "register" | "apikey">("login");
  const [email, setEmail] = useState("admin@voiceguard.ai");
  const [password, setPassword] = useState("VoiceGuardDemo!2026");
  const [name, setName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [apiKey, setApiKey] = useState(current.apiKey);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (tab === "login") {
        const res = await api.login(email.trim(), password);
        const next: OperatorSession = {
          name: res.user.name,
          role: res.user.role,
          email: res.user.email,
          orgName: res.user.org_name,
          apiKey: "",
          accessToken: res.access_token,
        };
        saveOperatorSession(next);
        onSessionChanged(next);
        onClose();
      } else if (tab === "register") {
        const res = await api.register({
          org_name: orgName.trim(),
          email: email.trim(),
          name: name.trim(),
          password,
        });
        const next: OperatorSession = {
          name: res.user.name,
          role: res.user.role,
          email: res.user.email,
          orgName: res.user.org_name,
          apiKey: "",
          accessToken: res.access_token,
        };
        saveOperatorSession(next);
        onSessionChanged(next);
        onClose();
      } else {
        const next: OperatorSession = {
          ...current,
          apiKey: apiKey.trim(),
          accessToken: "",
        };
        saveOperatorSession(next);
        onSessionChanged(next);
        onClose();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogout() {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    clearOperatorAuth();
    onSessionChanged(getOperatorSession());
    onClose();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#03142D]/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white text-[#03142D] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 bg-[#03142D] px-5 py-4 text-white rounded-t-lg">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#EE6047]" />
            <h2 className="text-sm font-semibold">Account & Organization Access</h2>
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            className="rounded p-1 text-slate-300 hover:bg-white/10 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-5 space-y-4">
          <div className="rounded border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-500">Active Organization</span>
              <span className="font-semibold text-[#03142D]">{current.orgName}</span>
            </div>
            <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
              <span>{current.email}</span>
              <span className="font-mono font-semibold text-[#EE6047]">{current.role}</span>
            </div>
          </div>

          <div className="flex gap-1.5 border-b border-slate-200 pb-3">
            {(["login", "register", "apikey"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => {
                  setTab(t);
                  setError(null);
                }}
                className={`rounded px-3 py-1.5 text-xs font-semibold capitalize ${
                  tab === t
                    ? "bg-[#03142D] text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {t === "apikey" ? "API Key" : t}
              </button>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="space-y-3">
            {tab === "register" && (
              <>
                <div>
                  <label className="block text-xs font-medium text-[#03142D]">
                    Organization Name
                  </label>
                  <input
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    required
                    placeholder="Acme Lending Corp"
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D] focus:border-[#03142D] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#03142D]">
                    Full Name
                  </label>
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                    placeholder="Alex Rivera"
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D] focus:border-[#03142D] focus:outline-none"
                  />
                </div>
              </>
            )}

            {tab !== "apikey" ? (
              <>
                <div>
                  <label className="block text-xs font-medium text-[#03142D]">Email</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D] focus:border-[#03142D] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#03142D]">
                    Password
                  </label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={tab === "register" ? 8 : 1}
                    className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-xs text-[#03142D] focus:border-[#03142D] focus:outline-none"
                  />
                </div>
              </>
            ) : (
              <div>
                <label className="block text-xs font-medium text-[#03142D]">
                  X-API-Key Header
                </label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Optional in local open mode"
                  className="mt-1 w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs text-[#03142D]"
                />
              </div>
            )}

            {error && (
              <div className="rounded border border-[#EE6047]/40 bg-[#EE6047]/10 px-3 py-2 text-xs text-[#EE6047]">
                {error}
              </div>
            )}

            <div className="flex items-center justify-between pt-2">
              {current.accessToken ? (
                <button
                  type="button"
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded border border-[#EE6047]/40 px-3 py-1.5 text-xs font-medium text-[#EE6047]"
                >
                  <LogOut className="h-3.5 w-3.5" /> Sign Out
                </button>
              ) : (
                <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                  <Lock className="h-3 w-3" /> Demo: admin@voiceguard.ai
                </span>
              )}
              <button
                type="submit"
                disabled={submitting}
                className="rounded bg-[#EE6047] px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
              >
                {submitting
                  ? "Working..."
                  : tab === "login"
                  ? "Sign In"
                  : tab === "register"
                  ? "Create Tenant"
                  : "Save Key"}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
