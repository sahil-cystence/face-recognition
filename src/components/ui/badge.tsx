import { AlertTriangle, CheckCircle2, CircleDashed, Clock3, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import { statusBadges, type Tone } from "@/utils/labels";

const tones: Record<Tone, string> = {
  good: "bg-good-soft text-good",
  warning: "bg-warning-soft text-warning",
  critical: "bg-critical-soft text-critical",
  info: "bg-info-soft text-info",
  neutral: "bg-subtle text-muted",
};
const icons = {
  good: CheckCircle2,
  warning: AlertTriangle,
  critical: XCircle,
  info: Clock3,
  neutral: CircleDashed,
};

export function StatusBadge({ status }: { status: string }) {
  const { label, tone } = statusBadges[status] ?? { label: status, tone: "neutral" as const };
  const Icon = icons[tone];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap",
        tones[tone],
      )}
    >
      <Icon aria-hidden className="size-3.5" />
      {label}
    </span>
  );
}
