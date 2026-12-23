import Link from "next/link";
import { DataTable, TwoLines } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { routes } from "@/config/routes";
import { departmentOptions, deviceOptions, listMonthly, readParams } from "@/lib/queries";
import { formatMinutes, today } from "@/utils/date";
import type { SearchParams } from "@/utils/types";

export async function MonthlyView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { month, department, device, page } = params;
  const [summary, departments, devices] = await Promise.all([
    listMonthly({ month, department, device, page }),
    departmentOptions(),
    deviceOptions(),
  ]);
  const currentMonth = today().slice(0, 7);
  return (
    <>
      <FilterBar
        filters={[
          {
            name: "month",
            label: "Month",
            type: "month",
            max: currentMonth,
            defaultValue: summary.results[0]?.month ?? currentMonth,
          },
          { name: "department", label: "Department", type: "select", options: departments },
          { name: "device", label: "Assigned to device", type: "select", options: devices },
        ]}
      />
      {summary.error && <Alert>{summary.error}</Alert>}
      <DataTable
        caption="Monthly totals"
        rows={summary.results}
        rowKey={(row) => row.employee}
        empty="Nobody was employed in this month, or the filters exclude everyone."
        columns={[
          {
            header: "Employee",
            cell: (row) => (
              <TwoLines
                main={
                  <Link href={routes.employeeAttendance(row.employee)} className="hover:underline">
                    {row.employee_name}
                  </Link>
                }
                sub={[row.employee_code, row.department_name].filter(Boolean).join(" · ")}
              />
            ),
          },
          { header: "Scheduled", cell: (row) => row.work_days, numeric: true },
          { header: "Present", cell: (row) => row.present_days, numeric: true },
          { header: "Absent", cell: (row) => row.absent_days, numeric: true },
          { header: "Incomplete", cell: (row) => row.incomplete_days, numeric: true },
          { header: "Late days", cell: (row) => row.late_days, numeric: true },
          { header: "Late", cell: (row) => formatMinutes(row.late_minutes), numeric: true },
          {
            header: "Left early",
            cell: (row) => formatMinutes(row.early_leave_minutes),
            numeric: true,
          },
          { header: "Worked", cell: (row) => formatMinutes(row.worked_minutes), numeric: true },
        ]}
      />
      <Pagination count={summary.count} params={params} />
    </>
  );
}
