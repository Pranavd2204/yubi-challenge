import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Bell,
  Calendar,
  FileSearch,
  GitBranch,
  Home,
  Menu,
  Plus,
  Radio,
  Search,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { api, type OperatorSession } from "../api/client";
import type { CallSummaryItem } from "../types/audit";

const SIDEBAR_LINKS = [
  { to: "/dashboard", end: true, label: "Overview", icon: Activity },
  { to: "/dashboard/live", label: "Live Monitoring", icon: Radio },
  { to: "/dashboard/audits", label: "Call Audits", icon: FileSearch },
  { to: "/dashboard/policies", label: "Policy Management", icon: Shield },
  { to: "/dashboard/analytics", label: "Safety Analytics", icon: BarChart3 },
  { to: "/dashboard/regression", label: "Regression Testing", icon: GitBranch },
  { to: "/dashboard/incidents", label: "Incident Management", icon: ShieldAlert },
  { to: "/dashboard/settings", label: "Settings", icon: Settings },
];

export function DashboardLayout({
  session,
  dateRange,
  onDateRangeChange,
  onOpenAuth,
  onOpenSim,
  refreshSignal,
}: {
  session: OperatorSession;
  dateRange: string;
  onDateRangeChange: (val: string) => void;
  onOpenAuth: () => void;
  onOpenSim: () => void;
  refreshSignal: number;
}) {
  const navigate = useNavigate();
  const [mobileMenu, setMobileMenu] = useState(false);
  const [globalSearch, setGlobalSearch] = useState("");
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [alerts, setAlerts] = useState<CallSummaryItem[]>([]);

  useEffect(() => {
    api
      .listCalls({ limit: 8, offset: 0 })
      .then((res) => setAlerts(res.items.filter((c) => c.violation_count > 0)))
      .catch(() => {});
  }, [refreshSignal]);

  function handleSearchSubmit(e: React.FormEvent) {
    e.preventDefault();
    const q = globalSearch.trim();
    navigate(q ? `/dashboard/audits?search=${encodeURIComponent(q)}` : "/dashboard/audits");
  }

  const initials = session.name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const sidebarBody = (
    <div className="flex h-full flex-col justify-between bg-[#03142D] p-4 text-white">
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded bg-[#EE6047] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-sm font-bold text-white">VoiceGuard AI</div>
              <div className="text-[10px] text-[#DCDC5B]">{session.orgName}</div>
            </div>
          </Link>
          <button
            onClick={() => setMobileMenu(false)}
            aria-label="Close sidebar"
            className="rounded p-1 text-slate-300 hover:bg-white/10 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="space-y-1">
          {SIDEBAR_LINKS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileMenu(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded px-3 py-2 text-xs font-medium transition-colors ${
                    isActive
                      ? "border-l-4 border-[#EE6047] bg-[#1E2737] text-white"
                      : "text-slate-300 hover:bg-[#1E2737]/60 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-white/10 pt-3">
          <Link
            to="/"
            className="flex items-center gap-2.5 rounded px-3 py-2 text-xs text-slate-300 hover:bg-[#1E2737]/60 hover:text-white"
          >
            <Home className="h-4 w-4" />
            <span>Landing Page</span>
          </Link>
        </div>
      </div>

      <div className="space-y-3 pt-4">
        <div className="rounded border border-white/10 bg-[#1E2737] p-3 text-[11px]">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-slate-200">Invariants Guard</span>
            <span className="font-mono font-bold text-[#DCDC5B]">10/10</span>
          </div>
          <div className="mt-1 text-[10px] text-slate-300">
            Critical floor: Risk &ge; 85
          </div>
        </div>

        <button
          onClick={onOpenAuth}
          className="flex w-full items-center gap-2.5 rounded border border-white/10 bg-[#1E2737] px-3 py-2.5 text-left hover:border-[#DCDC5B]/50"
        >
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#EE6047] text-[11px] font-bold text-white">
            {initials || "SL"}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-semibold text-white">{session.name}</div>
            <div className="truncate text-[10px] text-slate-300">{session.role}</div>
          </div>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#03142D] flex">
      <aside className="hidden lg:block w-60 shrink-0 bg-[#03142D]">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarBody}</div>
      </aside>

      {mobileMenu && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#03142D]/70 backdrop-blur-sm"
            onClick={() => setMobileMenu(false)}
          />
          <aside className="relative z-10 w-64 max-w-[85vw] bg-[#03142D]">
            {sidebarBody}
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <button
              onClick={() => setMobileMenu(true)}
              aria-label="Open navigation menu"
              className="rounded border border-slate-300 p-2 text-[#03142D] lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>

            <form onSubmit={handleSearchSubmit} className="relative max-w-md flex-1">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search Call ID, agent, or transcript..."
                className="w-full rounded border border-slate-300 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-[#03142D] focus:border-[#03142D] focus:bg-white focus:outline-none"
              />
            </form>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden sm:flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-[#03142D]">
              <Calendar className="h-3.5 w-3.5 text-slate-500" />
              <select
                aria-label="Date range"
                value={dateRange}
                onChange={(e) => onDateRangeChange(e.target.value)}
                className="bg-transparent text-xs font-medium text-[#03142D] focus:outline-none"
              >
                <option value="today">Today</option>
                <option value="7d">Last 7 Days</option>
                <option value="30d">Last 30 Days</option>
                <option value="all">All Time</option>
              </select>
            </div>

            <div className="relative">
              <button
                onClick={() => setAlertsOpen((o) => !o)}
                aria-label="Notifications"
                className="relative rounded border border-slate-300 bg-white p-2 text-[#03142D] hover:bg-slate-50"
              >
                <Bell className="h-4 w-4" />
                {alerts.length > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-[#EE6047] text-[9px] font-bold text-white">
                    {alerts.length}
                  </span>
                )}
              </button>

              {alertsOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-lg border border-slate-200 bg-white p-3 shadow-xl z-40">
                  <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2 text-xs font-bold text-[#03142D]">
                    <span>Safety Alerts ({alerts.length})</span>
                    <button
                      onClick={() => setAlertsOpen(false)}
                      className="text-slate-400 hover:text-[#03142D]"
                    >
                      Close
                    </button>
                  </div>
                  {alerts.length === 0 ? (
                    <p className="text-xs text-slate-500">No active alerts.</p>
                  ) : (
                    <div className="space-y-1.5 max-h-60 overflow-y-auto">
                      {alerts.map((a) => (
                        <button
                          key={a.call_id}
                          onClick={() => {
                            setAlertsOpen(false);
                            navigate(`/dashboard/audits/${encodeURIComponent(a.call_id)}`);
                          }}
                          className="flex w-full items-center justify-between rounded border border-slate-100 bg-slate-50 px-2.5 py-2 text-left text-xs hover:border-[#EE6047]/50"
                        >
                          <div>
                            <div className="font-mono font-semibold text-[#03142D]">
                              {a.call_id}
                            </div>
                            <div className="text-[10px] text-slate-500">{a.agent_id}</div>
                          </div>
                          <span className="rounded bg-[#EE6047] px-1.5 py-0.5 text-[10px] font-semibold text-white">
                            {a.final_severity}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              onClick={onOpenSim}
              className="inline-flex items-center gap-1.5 rounded bg-[#EE6047] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90"
            >
              <Plus className="h-3.5 w-3.5" /> Simulate Call
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
