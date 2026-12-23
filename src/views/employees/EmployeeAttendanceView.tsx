import { FilterBar } from "@/components/common/FilterBar";
import { Pagination } from "@/components/common/Pagination";
import { StatTile } from "@/components/dashboard/StatTile";
import { RecordsTable } from "@/components/tables/RecordsTable";
import { Alert } from "@/components/ui/alert";
import { getEmployee, listEmployeeRecords, listMonthly, readParams } from "@/lib/queries";
import { formatMinutes, today } from "@/utils/date";
import type { IdParams, SearchParams } from "@/utils/types";

export async function EmployeeAttendanceView({
  params,
  searchParams,
}: {
  params: IdParams;
  searchParams: SearchParams;
}) {
  const query = await readParams(searchParams);
  const employee = await getEmployee((await params).id);
  const { date_from, date_to, page } = query;
  const [monthly, records] = await Promise.all([
    listMonthly({ employee: employee.id }),
    listEmployeeRecords(employee.id, { date_from, date_to, page }),
  ]);
  const month = monthly.results[0];
  return (
    <>
      {month && (
        <section>
          <h2 className="mb-3 text-base font-semibold">This month</h2>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatTile
              label="Days present"
              value={month.present_days}
              note={`${month.work_days} scheduled so far`}
            />
            <StatTile label="Days absent" value={month.absent_days} />
            <StatTile
              label="Days late"
              value={month.late_days}
              note={`${formatMinutes(month.late_minutes)} in total`}
            />
            <StatTile label="Time worked" value={formatMinutes(month.worked_minutes)} />
          </div>
        </section>
      )}
      <FilterBar
        filters={[
          { name: "date_from", label: "From", type: "date", max: today() },
          { name: "date_to", label: "To", type: "date" },
        ]}
      />
      {records.error && <Alert>{records.error}</Alert>}
      <RecordsTable rows={records.results} showEmployee={false} />
      <Pagination count={records.count} params={query} />
    </>
  );
}
