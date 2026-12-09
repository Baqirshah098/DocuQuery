import type { UsageRow } from "@/lib/types";

export function UsageCard({ usage }: { usage: UsageRow | null }) {
  const questions = usage?.daily_questions_used ?? 0;
  const uploads = usage?.monthly_uploads_used ?? 0;
  return (
    <div className="rounded-xl border border-line bg-elevated p-3">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted">Activity</p>
      <div className="space-y-3">
        <div className="flex items-center justify-between rounded-xl bg-success-soft px-3 py-3">
          <span className="text-xs font-medium text-success sm:text-sm">Questions asked</span>
          <span className="text-base font-bold text-success sm:text-lg">{questions}</span>
        </div>
        <div className="flex items-center justify-between rounded-xl bg-brand-soft px-3 py-3">
          <span className="text-xs font-medium text-brand sm:text-sm">Files uploaded</span>
          <span className="text-base font-bold text-brand sm:text-lg">{uploads}</span>
        </div>
      </div>
    </div>
  );
}
