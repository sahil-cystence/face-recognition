import { Alert } from "@/components/ui/alert";
import { Card, DescriptionList } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/badge";
import { getDevice, getDeviceStatus } from "@/lib/queries";
import { formatDateTime } from "@/utils/date";
import { directionModes, labelOf } from "@/utils/labels";
import type { IdParams } from "@/utils/types";

export async function DeviceOverviewView({ params }: { params: IdParams }) {
  const { id } = await params;
  const [device, status] = await Promise.all([getDevice(id), getDeviceStatus(id)]);
  const lastSync = status.last_sync;
  return (
    <>
      {status.last_error && <Alert>{status.last_error}</Alert>}
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Card title="Connection">
          <DescriptionList
            items={[
              ["Status", <StatusBadge key="status" status={status.status} />],
              ["Last seen", formatDateTime(status.last_seen_at)],
              ["Listener last active", formatDateTime(status.listener_heartbeat_at)],
              ["Events read up to", formatDateTime(status.event_cursor)],
              [
                "Last synchronization",
                lastSync && (
                  <span key="sync" className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={lastSync.status} />
                    {formatDateTime(lastSync.created_at)}
                  </span>
                ),
              ],
              ["Last synchronization error", lastSync?.error],
            ]}
          />
        </Card>
        <Card title="Details">
          <DescriptionList
            items={[
              ["Address", device.host],
              ["Connection type", labelOf(device.transport ?? "netsdk")],
              [
                "Port",
                device.transport === "cgi"
                  ? `${device.http_port} (${device.use_https ? "HTTPS" : "HTTP"})`
                  : device.sdk_port,
              ],
              ["User name", device.username],
              [
                "Direction of punches",
                directionModes.find(({ value }) => value === device.direction_mode)?.label,
              ],
              [
                "Clock",
                `${device.timezone}${device.clock_is_utc ? ", reports times in UTC" : ""}`,
              ],
              ["Model", device.model_name],
              ["Serial number", device.serial_number],
              ["Firmware", device.firmware],
            ]}
          />
        </Card>
      </div>
    </>
  );
}
