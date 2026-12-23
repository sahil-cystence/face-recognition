import { Card } from "@/components/ui/card";
import type { DailySummary } from "@/utils/types";

/** Share of each department's expected staff that has arrived. */
export function DepartmentPresence({ rows }: { rows: DailySummary[] }) {
  const departments = new Map<string, { arrived: number; expected: number }>();
  for (const row of rows) {
    if (!row.is_work_day) continue;
    const name = row.department_name ?? "No department";
    const entry = departments.get(name) ?? { arrived: 0, expected: 0 };
    entry.expected += 1;
    if (row.punches > 0) entry.arrived += 1;
    departments.set(name, entry);
  }
  return (
    <Card title="Arrived by department" description="Of the people scheduled today">
      {departments.size ? (
        <ul className="space-y-3">
          {[...departments]
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([name, { arrived, expected }]) => (
              <li key={name} className="text-sm">
                <div className="mb-1 flex justify-between gap-3">
                  <span className="truncate">{name}</span>
                  <span className="text-muted tabular-nums">
                    {arrived} of {expected}
                  </span>
                </div>
                <div aria-hidden className="h-2 rounded-full bg-brand-soft">
                  <div
                    className="h-full rounded-full bg-brand"
                    style={{ width: `${(arrived / expected) * 100}%` }}
                  />
                </div>
              </li>
            ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">Nobody is scheduled today.</p>
      )}
    </Card>
  );
}
