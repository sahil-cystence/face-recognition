import { AlertTriangle } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Alert({
  tone = "warning",
  children,
}: {
  tone?: "warning" | "critical";
  children: ReactNode;
}) {
  return (
    <div
      role={tone === "critical" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-2.5 rounded-lg px-4 py-3 text-sm",
        tone === "critical" ? "bg-critical-soft text-critical" : "bg-warning-soft text-warning",
      )}
    >
      <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}
