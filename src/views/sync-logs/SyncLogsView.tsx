import { AutoRefresh } from "@/components/common/AutoRefresh";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { SyncLogsTable } from "@/components/tables/SyncLogsTable";
import { Alert } from "@/components/ui/alert";
import { deviceOptions, listSyncLogs, readParams } from "@/lib/queries";
import { toOptions } from "@/utils/labels";
import type { SearchParams } from "@/utils/types";

export async function SyncLogsView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { device, status, trigger, page } = params;
  const [logs, devices] = await Promise.all([
    listSyncLogs({ device, status, trigger, page }),
    deviceOptions(),
  ]);
  return (
    <>
      <AutoRefresh
        active={logs.results.some((row) => ["queued", "running"].includes(row.status))}
      />
      <PageHeader title="Sync history" description="Every time attendance was read from a device." />
      <FilterBar
        filters={[
          { name: "device", label: "Device", type: "select", options: devices },
          {
            name: "status",
            label: "Status",
            type: "select",
            options: toOptions("queued", "running", "succeeded", "failed"),
          },
          {
            name: "trigger",
            label: "Trigger",
            type: "select",
            options: toOptions("manual", "scheduled", "reconnect"),
          },
        ]}
      />
      {logs.error && <Alert>{logs.error}</Alert>}
      <SyncLogsTable rows={logs.results} />
      <Pagination count={logs.count} params={params} />
    </>
  );
}
