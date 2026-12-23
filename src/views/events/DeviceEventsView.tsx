import { DataTable, TwoLines } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { deviceOptions, getMe, listDeviceEvents, readParams } from "@/lib/queries";
import { dayRange, formatDateTime } from "@/utils/date";
import { labelOf, toOptions } from "@/utils/labels";
import type { SearchParams } from "@/utils/types";

export async function DeviceEventsView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { device, processing, auth_method, source, device_user_id, page } = params;
  const range = dayRange(params.from ?? "", params.to ?? "");
  const [me, events, devices] = await Promise.all([
    getMe(),
    listDeviceEvents({
      device,
      processing,
      auth_method,
      source,
      device_user_id,
      occurred_after: range.after,
      occurred_before: range.before,
      page,
    }),
    deviceOptions(),
  ]);
  return (
    <>
      <PageHeader
        title="Device events"
        description="Everything the devices reported, including failed attempts and unknown people."
      />
      <FilterBar
        filters={[
          {
            name: "processing",
            label: "Outcome",
            type: "select",
            options: toOptions(
              "recorded",
              "failed_auth",
              "unknown_user",
              "not_attendance",
              "repeated",
              "invalid_time",
            ),
          },
          { name: "device", label: "Device", type: "select", options: devices },
          {
            name: "auth_method",
            label: "Method",
            type: "select",
            options: toOptions("face", "card", "pin", "mixed", "other"),
          },
          {
            name: "source",
            label: "Source",
            type: "select",
            options: toOptions("realtime", "history", "bridge"),
          },
          { name: "device_user_id", label: "Person ID", type: "text", placeholder: "Exact ID" },
          { name: "from", label: "From", type: "date" },
          { name: "to", label: "To", type: "date" },
        ]}
      />
      {events.error && <Alert>{events.error}</Alert>}
      <DataTable
        caption="Device events"
        rows={events.results}
        rowKey={(row) => row.id}
        empty="No events in this selection."
        columns={[
          { header: "Time", cell: (row) => formatDateTime(row.occurred_at) },
          {
            header: "Person",
            cell: (row) => (
              <TwoLines
                main={row.employee_name ?? "Not known"}
                sub={row.device_user_id || row.card_number}
              />
            ),
          },
          { header: "Outcome", cell: (row) => <StatusBadge status={row.processing} /> },
          { header: "Method", cell: (row) => labelOf(row.auth_method) },
          { header: "Device", cell: (row) => row.device_name },
          { header: "Source", cell: (row) => labelOf(row.source) },
          {
            header: "Actions",
            cell: (row) => (
              <div className="flex gap-2">
                <ButtonLink href={routes.modal.deviceEvent(row.id)} variant="ghost" size="sm">
                  Details
                </ButtonLink>
                {me.canManage && row.processing === "unknown_user" && row.device_user_id && (
                  <ButtonLink
                    href={routes.modal.assignEmployee(row.device, row.device_user_id)}
                    variant="secondary"
                    size="sm"
                  >
                    Assign
                  </ButtonLink>
                )}
              </div>
            ),
          },
        ]}
      />
      <Pagination count={events.count} params={params} />
    </>
  );
}
