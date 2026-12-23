import Link from "next/link";
import { DataTable, TwoLines, type Column } from "@/components/common/DataTable";
import { routes } from "@/config/routes";
import { formatDay, formatTime } from "@/utils/date";
import { labelOf } from "@/utils/labels";
import type { AttendanceRecord } from "@/utils/types";

export function RecordsTable({
  rows,
  showEmployee = true,
}: {
  rows: AttendanceRecord[];
  showEmployee?: boolean;
}) {
  const employee: Column<AttendanceRecord> = {
    header: "Employee",
    cell: (row) => (
      <TwoLines
        main={
          <Link href={routes.employee(row.employee)} className="hover:underline">
            {row.employee_name}
          </Link>
        }
        sub={row.employee_code}
      />
    ),
  };
  return (
    <DataTable
      caption="Punches"
      rows={rows}
      rowKey={(row) => row.id}
      empty="No punches in this selection."
      columns={[
        ...(showEmployee ? [employee] : []),
        { header: "Working day", cell: (row) => formatDay(row.attendance_date) },
        { header: "Time", cell: (row) => formatTime(row.occurred_at), numeric: true },
        { header: "Direction", cell: (row) => labelOf(row.direction) },
        { header: "Method", cell: (row) => labelOf(row.auth_method) },
        { header: "Device", cell: (row) => row.device_name },
      ]}
    />
  );
}
