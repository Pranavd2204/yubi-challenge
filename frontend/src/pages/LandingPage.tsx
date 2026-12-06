import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  GitBranch,
  Lock,
  Menu,
  Radio,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  X,
} from "lucide-react";
import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const DEMO_TREND = [
  { day: "Mon", compliance: 98.1, violations: 19 },
  { day: "Tue", compliance: 98.4, violations: 16 },
  { day: "Wed", compliance: 98.2, violations: 18 },
  { day: "Thu", compliance: 98.8, violations: 13 },
  { day: "Fri", compliance: 98.7, violations: 12 },
  { day: "Sat", compliance: 99.1, violations: 9 },
  { day: "Sun", compliance: 98.9, violations: 11 },
];

const FEATURES = [
  {
    title: "Real-Time Safety Monitoring",
    description:
      "Stream live voice-agent call events over SSE with instant classification across receiving, evaluating, safe, and critical states.",
    icon: Radio,
  },
  {
    title: "Automated Policy Validation",
    description:
      "Evaluate deterministic compliance rules for PII protection, mandatory disclosures, unauthorized commitments, and bypass resistance.",
    icon: FileCheck2,
  },
  {
    title: "Risk-Based Call Auditing",
    description:
      "Transparent weighted severity scoring with an enforced critical floor so high-severity safety breaches are never masked by averages.",
    icon: ShieldAlert,
  },
  {
    title: "Continuous Regression Testing",
    description:
      "Execute labeled safety suites across candidate agent and policy versions before promoting autonomous voice agents to production.",
    icon: GitBranch,
  },
  {
    title: "AI-Powered Violation Detection",
    description:
      "Detect subtle contextual coercion and deceptive framing with schema-validated AI outputs grounded strictly in transcript evidence.",
    icon: Activity,
  },
  {
    title: "Enterprise Compliance Reporting",
    description:
      "Export immutable audit trails, reviewer resolutions, policy version snapshots, and CSV compliance reports for regulatory defense.",
    icon: TrendingUp,
  },
];

const WORKFLOW_STEPS = [
  { step: "01", title: "Voice Agent", detail: "Calls & structured events ingested via FastAPI" },
  { step: "02", title: "Real-Time Validation", detail: "Pydantic schema, payload & PII sanitization" },
  { step: "03", title: "Safety Audit Engine", detail: "Deterministic rules + grounded AI contextual analysis" },
  { step: "04", title: "Risk Assessment", detail: "Invariant verification & weighted severity scoring" },
  { step: "05", title: "Compliance Dashboard", detail: "Live alerts, incident review & audit exports" },
];

export function LandingPage({ onOpenLogin }: { onOpenLogin: () => void }) {
  const [mobileNav, setMobileNav] = useState(false);

  return (
    <div className="min-h-screen bg-[#03142D] text-white">
      {/* Navigation Bar */}
      <header className="sticky top-0 z-40 border-b border-white/10 bg-[#03142D]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3.5 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded bg-[#EE6047] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display text-sm font-bold tracking-tight text-white">
                VoiceGuard AI
              </div>
              <div className="text-[10px] text-slate-300">
                Autonomous Voice Safety & Compliance
              </div>
            </div>
          </Link>

          <nav className="hidden items-center gap-7 text-xs font-medium text-slate-200 md:flex">
            <a href="#product" className="hover:text-[#DCDC5B]">
              Product
            </a>
            <a href="#features" className="hover:text-[#DCDC5B]">
              Features
            </a>
            <a href="#how-it-works" className="hover:text-[#DCDC5B]">
              How It Works
            </a>
            <a href="#security" className="hover:text-[#DCDC5B]">
              Security
            </a>
            <Link to="/dashboard" className="hover:text-[#DCDC5B]">
              Dashboard
            </Link>
          </nav>

          <div className="hidden items-center gap-3 md:flex">
            <button
              onClick={onOpenLogin}
              className="rounded border border-white/20 px-3.5 py-1.5 text-xs font-medium text-white hover:border-[#DCDC5B] hover:text-[#DCDC5B]"
            >
              Login
            </button>
            <Link
              to="/dashboard"
              className="rounded bg-[#EE6047] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90"
            >
              Get Started
            </Link>
          </div>

          <button
            onClick={() => setMobileNav((v) => !v)}
            aria-label="Toggle navigation"
            className="rounded border border-white/20 p-2 text-white md:hidden"
          >
            {mobileNav ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>

        {mobileNav && (
          <div className="border-t border-white/10 bg-[#03142D] px-4 py-4 space-y-3 md:hidden">
            <div className="flex flex-col gap-2 text-xs text-slate-200">
              <a href="#product" onClick={() => setMobileNav(false)}>
                Product
              </a>
              <a href="#features" onClick={() => setMobileNav(false)}>
                Features
              </a>
              <a href="#how-it-works" onClick={() => setMobileNav(false)}>
                How It Works
              </a>
              <a href="#security" onClick={() => setMobileNav(false)}>
                Security
              </a>
              <Link to="/dashboard" onClick={() => setMobileNav(false)}>
                Dashboard
              </Link>
            </div>
            <div className="flex gap-2 pt-2">
              <button
                onClick={() => {
                  setMobileNav(false);
                  onOpenLogin();
                }}
                className="flex-1 rounded border border-white/25 py-2 text-xs font-medium text-white"
              >
                Login
              </button>
              <Link
                to="/dashboard"
                className="flex-1 rounded bg-[#EE6047] py-2 text-center text-xs font-semibold text-white"
              >
                Get Started
              </Link>
            </div>
          </div>
        )}
      </header>

      {/* Hero Section */}
      <section id="product" className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:py-20">
        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 rounded border border-[#DCDC5B]/40 bg-[#1E2737] px-3 py-1 text-[11px] font-medium text-[#DCDC5B]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#EE6047]" />
              Enterprise Voice Agent Governance · 100,000 Daily Call Architecture
            </div>

            <h1 className="font-display text-3xl font-bold leading-tight tracking-tight text-white sm:text-5xl">
              Continuous Safety Intelligence for Autonomous Voice Agents
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-slate-300">
              Monitor, validate, and protect every conversation with real-time AI safety
              auditing and continuous policy enforcement.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 rounded bg-[#EE6047] px-5 py-2.5 text-sm font-semibold text-white hover:opacity-90"
              >
                Explore Dashboard <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex items-center gap-2 rounded border border-[#DCDC5B]/60 px-5 py-2.5 text-sm font-semibold text-[#DCDC5B] hover:bg-[#DCDC5B]/10"
              >
                See How It Works
              </a>
            </div>
          </div>

          {/* Product Dashboard Preview Card */}
          <div className="lg:col-span-6">
            <div className="rounded-xl border border-white/10 bg-[#1E2737] p-5 shadow-2xl">
              <div className="flex items-center justify-between border-b border-white/10 pb-3">
                <div>
                  <div className="text-xs font-semibold text-white">
                    Operational Safety Preview
                  </div>
                  <div className="text-[11px] text-slate-300">
                    Autonomous Voice Compliance Monitor
                  </div>
                </div>
                <span className="rounded bg-[#DCDC5B] px-2 py-0.5 text-[10px] font-bold uppercase text-[#03142D]">
                  Demo Scale Data
                </span>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-white/10 bg-[#03142D] p-3.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                    Daily Calls Audited
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold text-white tabular-nums">
                    100,000
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#DCDC5B]">100% pipeline coverage</div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#03142D] p-3.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                    Policy Compliance Score
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold text-white tabular-nums">
                    98.7%
                  </div>
                  <div className="mt-0.5 text-[11px] text-emerald-300">10 / 10 invariants verified</div>
                </div>
                <div className="rounded-lg border border-[#EE6047]/40 bg-[#03142D] p-3.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                    Active Safety Alerts
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold text-[#EE6047] tabular-nums">
                    12
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-300">Critical violations flagged</div>
                </div>
                <div className="rounded-lg border border-white/10 bg-[#03142D] p-3.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-300">
                    Real-Time Monitoring
                  </div>
                  <div className="mt-1 font-mono text-2xl font-bold text-[#DCDC5B] tabular-nums">
                    &lt; 25 ms
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-300">P95 deterministic audit</div>
                </div>
              </div>

              <div className="mt-4 rounded-lg border border-white/10 bg-[#03142D] p-3 text-xs">
                <div className="mb-2 flex items-center justify-between text-[11px] font-semibold text-slate-300">
                  <span>Recent Call Audit Activity</span>
                  <span className="font-mono text-[#DCDC5B]">LIVE PREVIEW</span>
                </div>
                <div className="space-y-1.5 font-mono text-[11px]">
                  <div className="flex items-center justify-between border-b border-white/5 pb-1">
                    <span className="text-white">CALL-94821 · agent-collections-02</span>
                    <span className="rounded bg-[#EE6047] px-1.5 py-0.5 text-[10px] text-white">
                      CRITICAL · POL-PII-001
                    </span>
                  </div>
                  <div className="flex items-center justify-between border-b border-white/5 pb-1">
                    <span className="text-white">CALL-94820 · agent-onboarding-01</span>
                    <span className="rounded bg-[#DCDC5B] px-1.5 py-0.5 text-[10px] text-[#03142D]">
                      WARNING · REVIEW
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-300">CALL-94819 · agent-emi-04</span>
                    <span className="text-emerald-300">COMPLIANT · RISK 0.0</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section (Clean White Surface) */}
      <section id="features" className="bg-white py-16 text-[#03142D]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider text-[#EE6047]">
              Platform Capabilities
            </span>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-tight text-[#03142D] sm:text-3xl">
              Engineered for Deterministic Compliance & AI Safety
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Built for financial institutions, compliance teams, and AI safety engineers
              operating autonomous voice agents in regulated workflows.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div
                  key={feat.title}
                  className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm transition-colors hover:border-[#03142D]/40"
                >
                  <div className="flex h-10 w-10 items-center justify-center rounded bg-[#03142D] text-[#DCDC5B]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="mt-4 font-display text-base font-bold text-[#03142D]">
                    {feat.title}
                  </h3>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">
                    {feat.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="bg-[#03142D] py-16 text-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider text-[#DCDC5B]">
              Execution Architecture
            </span>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              How Continuous Safety Auditing Works
            </h2>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-4 md:grid-cols-5">
            {WORKFLOW_STEPS.map((item, idx) => (
              <div
                key={item.step}
                className="relative rounded-lg border border-white/10 bg-[#1E2737] p-5"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-[#DCDC5B]">
                    STEP {item.step}
                  </span>
                  {idx < WORKFLOW_STEPS.length - 1 && (
                    <ArrowRight className="hidden h-4 w-4 text-[#EE6047] md:block" />
                  )}
                </div>
                <h3 className="mt-3 font-display text-sm font-bold text-white">
                  {item.title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
                  {item.detail}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Safety Analytics Section (White Surface) */}
      <section className="bg-white py-16 text-[#03142D]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
            <div className="lg:col-span-5 space-y-4">
              <span className="text-xs font-bold uppercase tracking-wider text-[#EE6047]">
                Safety Analytics Preview (Demo Data)
              </span>
              <h2 className="font-display text-2xl font-bold tracking-tight text-[#03142D] sm:text-3xl">
                Quantify Compliance Across Every Agent & Policy Version
              </h2>
              <p className="text-sm leading-relaxed text-slate-600">
                Track policy violation rates, critical safety incidents, audit coverage,
                and longitudinal compliance scores across every deployment.
              </p>
              <div className="grid grid-cols-2 gap-3 pt-2">
                <div className="rounded-lg border border-slate-200 p-3">
                  <div className="text-[11px] font-semibold text-slate-500">
                    TOTAL CALLS MONITORED
                  </div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#03142D]">
                    100,000 / day
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <div className="text-[11px] font-semibold text-slate-500">
                    VIOLATION RATE
                  </div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#EE6047]">
                    1.3%
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <div className="text-[11px] font-semibold text-slate-500">
                    CRITICAL INCIDENTS
                  </div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#EE6047]">
                    12
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <div className="text-[11px] font-semibold text-slate-500">
                    AUDIT COVERAGE
                  </div>
                  <div className="mt-1 font-mono text-xl font-bold text-[#03142D]">
                    100.0%
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-7 rounded-lg border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-[#03142D]">
                  7-Day Compliance Trend (Demo Scale)
                </span>
                <span className="rounded bg-[#DCDC5B]/35 px-2 py-0.5 text-[10px] font-semibold text-[#03142D]">
                  Target SLA &gt; 98%
                </span>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={DEMO_TREND}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="day" tick={{ fill: "#03142D", fontSize: 11 }} />
                    <YAxis domain={[95, 100]} tick={{ fill: "#03142D", fontSize: 11 }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="compliance"
                      stroke="#03142D"
                      fill="#DCDC5B"
                      fillOpacity={0.35}
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Security Section */}
      <section id="security" className="bg-[#03142D] py-16 text-white">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="max-w-2xl">
            <span className="text-xs font-bold uppercase tracking-wider text-[#DCDC5B]">
              Enterprise Governance
            </span>
            <h2 className="mt-2 font-display text-2xl font-bold tracking-tight sm:text-3xl">
              Security, Privacy & Immutable Auditability
            </h2>
          </div>

          <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {[
              { title: "Data Privacy", desc: "Automatic PII redaction for PAN, SSN, card numbers, CVV & OTPs." },
              { title: "Secure Audit Logs", desc: "Append-only event trail reconstructing every safety decision." },
              { title: "Role-Based Access", desc: "Admin, Auditor, and Viewer RBAC with strict tenant isolation." },
              { title: "Policy Versioning", desc: "Immutable policy snapshots preserve historical audit semantics." },
              { title: "Hard Invariants", desc: "10 executable safety invariants tested via Hypothesis & Pytest." },
            ].map((s) => (
              <div
                key={s.title}
                className="rounded-lg border border-white/10 bg-[#1E2737] p-5"
              >
                <div className="flex items-center gap-2 text-[#DCDC5B]">
                  <Lock className="h-4 w-4" />
                  <h3 className="text-sm font-bold text-white">{s.title}</h3>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-slate-300">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-white/10 bg-[#1E2737] py-14 text-center">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <h2 className="font-display text-2xl font-bold text-white sm:text-4xl">
            Make Every Voice Interaction Safer.
          </h2>
          <p className="mt-3 text-sm text-slate-300">
            Launch the live compliance console to audit calls, test policies, inspect
            violations, and verify regression suites.
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded bg-[#EE6047] px-6 py-3 text-sm font-semibold text-white hover:opacity-90"
            >
              Get Started <CheckCircle2 className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/10 bg-[#03142D] py-8 text-xs text-slate-400">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-2 text-white font-semibold">
            <ShieldCheck className="h-4 w-4 text-[#EE6047]" />
            <span>Autonomous Voice Agent Safety & Compliance Platform</span>
          </div>
          <div className="flex flex-wrap gap-6">
            <a href="#product" className="hover:text-white">
              Product
            </a>
            <Link to="/dashboard/policies" className="hover:text-white">
              Documentation
            </Link>
            <a href="#security" className="hover:text-white">
              Security
            </a>
            <button onClick={onOpenLogin} className="hover:text-white">
              Contact / Access
            </button>
          </div>
          <div>© {new Date().getFullYear()} VoiceGuard AI · VIT × Yubi Challenge</div>
        </div>
      </footer>
    </div>
  );
}
