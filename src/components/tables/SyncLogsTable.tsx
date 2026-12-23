import Link from "next/link";
import { DataTable, type Column } from "@/components/common/DataTable";
import { StatusBadge } from "@/components/ui/badge";
import { routes } from "@/config/routes";
import { formatDateTime } from "@/utils/date";
import { labelOf } from "@/utils/labels";
import type { SyncLog } from "@/utils/types";

export function SyncLogsTable({ rows, showDevice = true }: { rows: SyncLog[]; showDevice?: boolean }) {
  const device: Column<SyncLog> = {
    header: "Device",
    cell: (row) => (
      <Link href={routes.device(row.device)} className="font-medium hover:underline">
        {row.device_name}
      </Link>
    ),
  };
  return (
    <DataTable
      caption="Synchronization runs"
      rows={rows}
      rowKey={(row) => row.id}
      empty="No synchronization has run yet."
      columns={[
        ...(showDevice ? [device] : []),
        { header: "Requested", cell: (row) => formatDateTime(row.created_at) },
        { header: "Trigger", cell: (row) => labelOf(row.trigger) },
        {
          header: "Status",
          cell: (row) => (
            <>
              <StatusBadge status={row.status} />
              {row.error && <p className="mt-1 max-w-80 text-xs text-muted">{row.error}</p>}
            </>
          ),
        },
        {
          header: "Period",
          cell: (row) =>
            row.range_start
              ? `${formatDateTime(row.range_start)} – ${formatDateTime(row.range_end)}`
              : "New events",
        },
        { header: "Read", cell: (row) => row.events_fetched, numeric: true },
        { header: "New", cell: (row) => row.events_created, numeric: true },
        { header: "Failed", cell: (row) => row.events_failed, numeric: true },
        { header: "Finished", cell: (row) => formatDateTime(row.finished_at) },
      ]}
    />
  );
}
