import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import { DataTable, TwoLines } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { departmentOptions, deviceOptions, listDaily, readParams } from "@/lib/queries";
import { addDays, formatDay, formatMinutes, formatTime, isDay, today } from "@/utils/date";
import type { SearchParams } from "@/utils/types";

export async function DailyView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { date, department, device, page } = params;
  const [summary, departments, devices] = await Promise.all([
    listDaily({ date, department, device, page }),
    departmentOptions(),
    deviceOptions(),
  ]);
  const currentDay = today();
  const day = date && isDay(date) ? date : (summary.results[0]?.date ?? currentDay);
  const dayLink = (target: string) => {
    const query = new URLSearchParams({ ...params, date: target });
    query.delete("page");
    return `?${query}`;
  };
  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <FilterBar
          filters={[
            { name: "date", label: "Day", type: "date", max: currentDay, defaultValue: day },
            { name: "department", label: "Department", type: "select", options: departments },
            { name: "device", label: "Assigned to device", type: "select", options: devices },
          ]}
        />
        <div className="flex gap-2">
          <ButtonLink href={dayLink(addDays(day, -1))} variant="secondary">
            <ChevronLeft aria-hidden /> Day before
          </ButtonLink>
          {day < currentDay && (
            <ButtonLink href={dayLink(addDays(day, 1))} variant="secondary">
              Day after <ChevronRight aria-hidden />
            </ButtonLink>
          )}
        </div>
      </div>
      {summary.error && <Alert>{summary.error}</Alert>}
      <h2 className="text-base font-semibold">{formatDay(day)}</h2>
      <DataTable
        caption={`Attendance on ${formatDay(day)}`}
        rows={summary.results}
        rowKey={(row) => row.employee}
        empty="Nobody was employed on this day, or the filters exclude everyone."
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
          { header: "Status", cell: (row) => <StatusBadge status={row.status} /> },
          { header: "Check-in", cell: (row) => formatTime(row.check_in), numeric: true },
          { header: "Check-out", cell: (row) => formatTime(row.check_out), numeric: true },
          { header: "Worked", cell: (row) => formatMinutes(row.worked_minutes), numeric: true },
          {
            header: "Late",
            cell: (row) => (row.late_minutes ? formatMinutes(row.late_minutes) : "–"),
            numeric: true,
          },
          {
            header: "Left early",
            cell: (row) => (row.early_leave_minutes ? formatMinutes(row.early_leave_minutes) : "–"),
            numeric: true,
          },
          { header: "Punches", cell: (row) => row.punches, numeric: true },
        ]}
      />
      <Pagination count={summary.count} params={params} />
    </>
  );
}
