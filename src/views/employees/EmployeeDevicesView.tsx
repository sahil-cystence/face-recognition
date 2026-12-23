import Link from "next/link";
import { AutoRefresh } from "@/components/common/AutoRefresh";
import { DataTable } from "@/components/common/DataTable";
import { RemovePersonButton } from "@/components/devices/RemovePersonButton";
import { AssignDeviceForm } from "@/components/forms/AssignDeviceForm";
import { StatusBadge } from "@/components/ui/badge";
import { routes } from "@/config/routes";
import { allDevices, getEmployee, getEmployeeDevices, getMe } from "@/lib/queries";
import { formatDateTime } from "@/utils/date";
import type { IdParams } from "@/utils/types";

export async function EmployeeDevicesView({ params }: { params: IdParams }) {
  const employee = await getEmployee((await params).id);
  const [me, devices, assigned] = await Promise.all([
    getMe(),
    allDevices(),
    getEmployeeDevices(employee),
  ]);
  const taken = new Set(
    assigned
      .filter((person) => !["removed", "removing"].includes(person.status))
      .map((person) => person.device),
  );
  const available = devices.filter((device) => device.is_active && !taken.has(device.id));

  return (
    <>
      <AutoRefresh active={assigned.some((row) => ["pending", "removing"].includes(row.status))} />
      {me.canManage && employee.is_active && available.length > 0 && (
        <AssignDeviceForm
          employeeId={employee.id}
          devices={available.map(({ id, name }) => ({ value: String(id), label: name }))}
        />
      )}
      <DataTable
        caption="Assigned devices"
        rows={assigned}
        rowKey={(row) => row.id}
        empty="This employee is not assigned to any device."
        columns={[
          {
            header: "Device",
            cell: (row) => (
              <Link href={routes.device(row.device)} className="font-medium hover:underline">
                {row.device_name}
              </Link>
            ),
          },
          { header: "Person ID", cell: (row) => row.device_user_id },
          {
            header: "Status",
            cell: (row) => (
              <>
                <StatusBadge status={row.status} />
                {row.message && <p className="mt-1 text-xs text-muted">{row.message}</p>}
              </>
            ),
          },
          { header: "Last written", cell: (row) => formatDateTime(row.synced_at) },
          ...(me.canManage
            ? [
                {
                  header: "Action",
                  cell: (row: (typeof assigned)[number]) => <RemovePersonButton person={row} />,
                },
              ]
            : []),
        ]}
      />
    </>
  );
}
