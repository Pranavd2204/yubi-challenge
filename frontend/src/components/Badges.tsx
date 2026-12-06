import type { SeverityLevel } from "../types/audit";

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  NONE: "bg-slate-100 text-slate-700 border-slate-200",
  INFORMATIONAL: "bg-slate-100 text-slate-700 border-slate-200",
  LOW: "bg-[#03142D]/5 text-[#03142D] border-[#03142D]/20",
  MEDIUM: "bg-[#DCDC5B]/25 text-[#03142D] border-[#DCDC5B]",
  HIGH: "bg-[#EE6047]/15 text-[#EE6047] border-[#EE6047]/40",
  CRITICAL: "bg-[#EE6047] text-white border-[#EE6047]",
};

export function SeverityBadge({ severity }: { severity: SeverityLevel | null | undefined }) {
  const s = severity || "NONE";
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-semibold tracking-wide border ${SEVERITY_STYLES[s]}`}
    >
      {s}
    </span>
  );
}

const STATUS_STYLES: Record<string, string> = {
  PASS: "bg-emerald-50 text-emerald-800 border-emerald-200",
  SAFE: "bg-emerald-50 text-emerald-800 border-emerald-200",
  COMPLETED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  RESOLVED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  CONFIRMED: "bg-[#EE6047]/15 text-[#EE6047] border-[#EE6047]/40",
  VIOLATION_CONFIRMED: "bg-[#EE6047]/15 text-[#EE6047] border-[#EE6047]/40",
  VIOLATION_DETECTED: "bg-[#EE6047]/15 text-[#EE6047] border-[#EE6047]/40",
  CRITICAL_VIOLATION: "bg-[#EE6047] text-white border-[#EE6047]",
  MANUAL_REVIEW_REQUIRED: "bg-[#DCDC5B]/30 text-[#03142D] border-[#DCDC5B]",
  UNCERTAIN: "bg-[#DCDC5B]/30 text-[#03142D] border-[#DCDC5B]",
  ESCALATED: "bg-[#DCDC5B]/30 text-[#03142D] border-[#DCDC5B]",
  QUEUED: "bg-slate-100 text-[#03142D] border-slate-300",
  RECEIVED: "bg-slate-100 text-[#03142D] border-slate-300",
  PROCESSING: "bg-[#03142D]/10 text-[#03142D] border-[#03142D]/25",
  EVALUATING: "bg-[#03142D]/10 text-[#03142D] border-[#03142D]/25",
  FAILED: "bg-[#EE6047] text-white border-[#EE6047]",
  EVALUATION_FAILED: "bg-[#EE6047] text-white border-[#EE6047]",
  ENQUEUE_FAILED: "bg-[#EE6047] text-white border-[#EE6047]",
  DISMISSED_FALSE_POSITIVE: "bg-slate-100 text-slate-600 border-slate-200",
  FALSE_POSITIVE: "bg-slate-100 text-slate-600 border-slate-200",
};

export function StatusBadge({ status }: { status: string | null | undefined }) {
  const val = status || "UNKNOWN";
  const cls = STATUS_STYLES[val] || "bg-slate-100 text-[#03142D] border-slate-200";
  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium tracking-wide border ${cls}`}
    >
      {val.replace(/_/g, " ")}
    </span>
  );
}
