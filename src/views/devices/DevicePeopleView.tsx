import { Plus } from "lucide-react";
import Link from "next/link";
import { AutoRefresh } from "@/components/common/AutoRefresh";
import { DataTable, TwoLines } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { Pagination } from "@/components/common/Pagination";
import { RemovePersonButton } from "@/components/devices/RemovePersonButton";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getDevice, getMe, listDevicePeople, readParams } from "@/lib/queries";
import { formatDateTime } from "@/utils/date";
import { toOptions } from "@/utils/labels";
import type { DeviceUser, IdParams, SearchParams } from "@/utils/types";

export async function DevicePeopleView({
  params,
  searchParams,
}: {
  params: IdParams;
  searchParams: SearchParams;
}) {
  const query = await readParams(searchParams);
  const device = await getDevice((await params).id);
  const { search, status, page } = query;
  const [me, people] = await Promise.all([
    getMe(),
    listDevicePeople(device.id, { search, status, page }),
  ]);
  return (
    <>
      <AutoRefresh
        active={people.results.some((row) => ["pending", "removing"].includes(row.status))}
      />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <FilterBar
          filters={[
            { name: "search", label: "Search", type: "text", placeholder: "Name, code or ID" },
            {
              name: "status",
              label: "Status",
              type: "select",
              options: toOptions("pending", "synced", "failed", "removing", "removed"),
            },
          ]}
        />
        {me.canManage && device.is_active && (
          <ButtonLink href={routes.modal.assignEmployee(device.id)}>
            <Plus aria-hidden /> Assign employee
          </ButtonLink>
        )}
      </div>
      {people.error && <Alert>{people.error}</Alert>}
      <DataTable
        caption={`People on ${device.name}`}
        rows={people.results}
        rowKey={(row) => row.id}
        empty={
          Object.keys(query).length
            ? "Nobody matches these filters."
            : "Nobody is assigned to this device yet."
        }
        columns={[
          {
            header: "Employee",
            cell: (row) => (
              <TwoLines
                main={
                  <Link href={routes.employeeCredentials(row.employee)} className="hover:underline">
                    {row.employee_name}
                  </Link>
                }
                sub={row.employee_code}
              />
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
                  cell: (row: DeviceUser) => <RemovePersonButton person={row} />,
                },
              ]
            : []),
        ]}
      />
      <Pagination count={people.count} params={query} />
    </>
  );
}
