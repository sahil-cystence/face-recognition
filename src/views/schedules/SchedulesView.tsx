import { Plus } from "lucide-react";
import Link from "next/link";
import { ActionButton } from "@/components/common/ActionButton";
import { DataTable } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getMe, listSchedules, readParams } from "@/lib/queries";
import { deleteSchedule } from "@/server-actions/schedules";
import { weekDays } from "@/utils/labels";
import type { SearchParams, WorkSchedule } from "@/utils/types";

const hours = (from?: string | null, until?: string | null) =>
  from && until ? `${from.slice(0, 5)}–${until.slice(0, 5)}` : "–";

export async function SchedulesView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const [me, schedules] = await Promise.all([
    getMe(),
    listSchedules({ search: params.search, page: params.page }),
  ]);
  return (
    <>
      <PageHeader
        title="Schedules"
        description="Working hours, in the local time of the devices."
        actions={
          me.canManage && (
            <ButtonLink href={routes.modal.addSchedule}>
              <Plus aria-hidden /> Add schedule
            </ButtonLink>
          )
        }
      />
      <FilterBar filters={[{ name: "search", label: "Search", type: "text" }]} />
      {schedules.error && <Alert>{schedules.error}</Alert>}
      <DataTable
        caption="Schedules"
        rows={schedules.results}
        rowKey={(row) => row.id}
        empty={params.search ? "No schedule matches." : "No schedules yet."}
        columns={[
          {
            header: "Name",
            cell: (row) => (
              <Link
                href={`${routes.employees}?schedule=${row.id}`}
                className="font-medium hover:underline"
              >
                {row.name}
              </Link>
            ),
          },
          { header: "Hours", cell: (row) => hours(row.start_time, row.end_time) },
          {
            header: "Work days",
            cell: (row) => row.work_days?.map((day) => weekDays[day]).join(", ") || "None",
          },
          { header: "Late after", cell: (row) => `${row.late_grace_minutes ?? 0} min` },
          { header: "Check-in window", cell: (row) => hours(row.check_in_from, row.check_in_until) },
          {
            header: "Check-out window",
            cell: (row) => hours(row.check_out_from, row.check_out_until),
          },
          ...(me.canManage
            ? [
                {
                  header: "Actions",
                  cell: (row: WorkSchedule) => (
                    <div className="flex gap-2">
                      <ButtonLink
                        href={routes.modal.editSchedule(row.id)}
                        variant="secondary"
                        size="sm"
                      >
                        Edit
                      </ButtonLink>
                      <ActionButton
                        variant="danger"
                        size="sm"
                        action={deleteSchedule.bind(null, row.id)}
                        confirm={{
                          title: `Delete ${row.name}?`,
                          description: "This only works while no employee uses it.",
                          label: "Delete",
                        }}
                      >
                        Delete
                      </ActionButton>
                    </div>
                  ),
                },
              ]
            : []),
        ]}
      />
      <Pagination count={schedules.count} params={params} />
    </>
  );
}
