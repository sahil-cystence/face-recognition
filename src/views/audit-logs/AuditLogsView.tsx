import { notFound } from "next/navigation";
import { DataTable } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { getMe, listAuditLogs, readParams } from "@/lib/queries";
import { dayRange, formatDateTime } from "@/utils/date";
import type { SearchParams } from "@/utils/types";

const ACTIONS = [
  "auth.login",
  "auth.login_failed",
  "employee.create",
  "employee.update",
  "employee.deactivate",
  "employee.activate",
  "face.upload",
  "face.enroll",
  "face.remove",
  "card.assign",
  "card.remove",
  "pin.set",
  "pin.remove",
  "device.assign_employee",
  "device.remove_employee",
  "device.sync",
  "device.test_connection",
  "attendance.sync",
  "attendancedevice.create",
  "attendancedevice.update",
  "department.create",
  "department.update",
  "department.delete",
  "workschedule.create",
  "workschedule.update",
  "workschedule.delete",
];

export async function AuditLogsView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  if (!(await getMe()).isAdmin) notFound();
  const range = dayRange(params.from ?? "", params.to ?? "");
  const logs = await listAuditLogs({
    action: params.action,
    created_at__gte: range.after,
    created_at__lte: range.before,
    page: params.page,
  });
  return (
    <>
      <PageHeader title="Audit log" description="Who changed what, newest first." />
      <FilterBar
        filters={[
          {
            name: "action",
            label: "Action",
            type: "select",
            options: ACTIONS.map((action) => ({ value: action, label: action })),
          },
          { name: "from", label: "From", type: "date" },
          { name: "to", label: "To", type: "date" },
        ]}
      />
      {logs.error && <Alert>{logs.error}</Alert>}
      <DataTable
        caption="Audit log"
        rows={logs.results}
        rowKey={(row) => row.id}
        empty="No entries in this selection."
        columns={[
          { header: "Time", cell: (row) => formatDateTime(row.created_at) },
          { header: "User", cell: (row) => row.actor_username ?? "–" },
          { header: "Action", cell: (row) => <code className="text-xs">{row.action}</code> },
          {
            header: "Object",
            cell: (row) => (row.object_type ? `${row.object_type} ${row.object_id}` : "–"),
          },
          {
            header: "Detail",
            cell: (row) => (
              <code className="text-xs break-words text-muted">
                {JSON.stringify(row.detail) === "{}" ? "–" : JSON.stringify(row.detail)}
              </code>
            ),
          },
          { header: "Address", cell: (row) => row.ip_address ?? "–" },
        ]}
      />
      <Pagination count={logs.count} params={params} />
    </>
  );
}
