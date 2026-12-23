import { Plus } from "lucide-react";
import Link from "next/link";
import { DataTable, TwoLines } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getMe, listDevices, readParams } from "@/lib/queries";
import { formatDateTime } from "@/utils/date";
import { labelOf, toOptions } from "@/utils/labels";
import type { SearchParams } from "@/utils/types";

export async function DevicesView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { search, status, is_active, page } = params;
  const [me, devices] = await Promise.all([
    getMe(),
    listDevices({ search, status, is_active, page }),
  ]);
  return (
    <>
      <PageHeader
        title="Devices"
        actions={
          me.isAdmin && (
            <ButtonLink href={routes.modal.addDevice}>
              <Plus aria-hidden /> Add device
            </ButtonLink>
          )
        }
      />
      <FilterBar
        filters={[
          {
            name: "search",
            label: "Search",
            type: "text",
            placeholder: "Name, location, address, serial",
          },
          {
            name: "status",
            label: "Connection",
            type: "select",
            options: toOptions("online", "offline", "auth_failed", "unknown"),
          },
          {
            name: "is_active",
            label: "Use",
            type: "select",
            options: [
              { value: "true", label: "In use" },
              { value: "false", label: "Retired" },
            ],
          },
        ]}
      />
      {devices.error && <Alert>{devices.error}</Alert>}
      <DataTable
        caption="Devices"
        rows={devices.results}
        rowKey={(row) => row.id}
        empty={
          Object.keys(params).length
            ? "No device matches these filters."
            : "No devices yet. An administrator can add the first one."
        }
        columns={[
          {
            header: "Device",
            cell: (row) => (
              <TwoLines
                main={
                  <Link href={routes.device(row.id)} className="hover:underline">
                    {row.name}
                  </Link>
                }
                sub={row.location}
              />
            ),
          },
          { header: "Address", cell: (row) => row.host },
          { header: "Connection", cell: (row) => labelOf(row.transport ?? "netsdk") },
          {
            header: "Status",
            cell: (row) => <StatusBadge status={row.is_active ? row.status : "inactive"} />,
          },
          { header: "Last seen", cell: (row) => formatDateTime(row.last_seen_at) },
        ]}
      />
      <Pagination count={devices.count} params={params} />
    </>
  );
}
