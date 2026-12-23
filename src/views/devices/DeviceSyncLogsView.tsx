import { History } from "lucide-react";
import { AutoRefresh } from "@/components/common/AutoRefresh";
import { Pagination } from "@/components/common/Pagination";
import { SyncLogsTable } from "@/components/tables/SyncLogsTable";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getDevice, getMe, listSyncLogs, readParams } from "@/lib/queries";
import type { IdParams, SearchParams } from "@/utils/types";

export async function DeviceSyncLogsView({
  params,
  searchParams,
}: {
  params: IdParams;
  searchParams: SearchParams;
}) {
  const query = await readParams(searchParams);
  const device = await getDevice((await params).id);
  const [me, logs] = await Promise.all([
    getMe(),
    listSyncLogs({ device: device.id, page: query.page }),
  ]);
  return (
    <>
      <AutoRefresh
        active={logs.results.some((row) => ["queued", "running"].includes(row.status))}
      />
      {me.isAdmin && device.is_active && (
        <div className="flex justify-end">
          <ButtonLink href={routes.modal.syncHistory(device.id)} variant="secondary">
            <History aria-hidden /> Fetch older attendance
          </ButtonLink>
        </div>
      )}
      <SyncLogsTable rows={logs.results} showDevice={false} />
      <Pagination count={logs.count} params={query} />
    </>
  );
}
