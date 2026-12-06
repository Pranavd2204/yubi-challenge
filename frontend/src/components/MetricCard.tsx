import type { ReactNode } from "react";

interface MetricCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: "default" | "coral" | "yellow" | "navy" | "emerald";
  icon?: ReactNode;
  badge?: string;
}

const ACCENTS = {
  default: "border-slate-200 bg-white",
  coral: "border-[#EE6047]/40 bg-white",
  yellow: "border-[#DCDC5B] bg-white",
  navy: "border-[#03142D] bg-[#03142D] text-white",
  emerald: "border-emerald-200 bg-white",
};

export function MetricCard({
  label,
  value,
  sublabel,
  accent = "default",
  icon,
  badge,
}: MetricCardProps) {
  const isDark = accent === "navy";
  return (
    <div
      className={`rounded-lg border p-4 shadow-sm transition-colors ${ACCENTS[accent]}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span
          className={`text-[11px] font-semibold uppercase tracking-wider ${
            isDark ? "text-slate-300" : "text-slate-500"
          }`}
        >
          {label}
        </span>
        <div className="flex items-center gap-1.5">
          {badge && (
            <span className="rounded bg-[#DCDC5B]/30 px-1.5 py-0.5 text-[10px] font-semibold text-[#03142D]">
              {badge}
            </span>
          )}
          {icon && (
            <span className={accent === "coral" ? "text-[#EE6047]" : isDark ? "text-[#DCDC5B]" : "text-[#03142D]"}>
              {icon}
            </span>
          )}
        </div>
      </div>
      <div
        className={`mt-2 text-2xl font-bold tracking-tight tabular-nums ${
          accent === "coral" ? "text-[#EE6047]" : isDark ? "text-white" : "text-[#03142D]"
        }`}
      >
        {value}
      </div>
      {sublabel && (
        <div className={`mt-1 text-xs ${isDark ? "text-slate-300" : "text-slate-500"}`}>
          {sublabel}
        </div>
      )}
    </div>
  );
}
