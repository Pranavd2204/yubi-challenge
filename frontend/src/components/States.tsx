import { AlertTriangle, Inbox } from "lucide-react";

export function LoadingPanel({ label = "Loading audit telemetry..." }: { label?: string }) {
  return (
    <div className="flex h-48 items-center justify-center rounded-lg border border-slate-200 bg-white text-sm text-slate-600 shadow-sm">
      <div className="flex items-center gap-3">
        <div className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-[#EE6047]" />
        <span>{label}</span>
      </div>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-[#EE6047]/40 bg-[#EE6047]/10 px-4 py-3 text-sm text-[#03142D]">
      <div className="flex items-center gap-2.5">
        <AlertTriangle className="h-4 w-4 shrink-0 text-[#EE6047]" />
        <span>{message}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded border border-[#EE6047] bg-[#EE6047] px-3 py-1 text-xs font-semibold text-white hover:opacity-90"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
      <Inbox className="h-8 w-8 text-slate-400" />
      <h3 className="mt-3 text-sm font-semibold text-[#03142D]">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
    </div>
  );
}
