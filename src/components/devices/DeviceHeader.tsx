import { Pencil, PlugZap, RefreshCw } from "lucide-react";
import { ActionButton } from "@/components/common/ActionButton";
import { LinkTabs } from "@/components/common/LinkTabs";
import { PageHeader } from "@/components/common/PageHeader";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getDevice, getMe } from "@/lib/queries";
import { setDeviceActive, syncDevice, testConnection } from "@/server-actions/devices";
import type { IdParams } from "@/utils/types";

export async function DeviceHeader({ params }: { params: IdParams }) {
  const { id } = await params;
  const [me, device] = await Promise.all([getMe(), getDevice(id)]);
  return (
    <>
      <PageHeader
        title={device.name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            {device.location || device.host}
            <StatusBadge status={device.is_active ? device.status : "inactive"} />
          </span>
        }
        actions={
          me.isAdmin && (
            <>
              <ActionButton
                variant="secondary"
                action={testConnection.bind(null, device.id)}
                pendingLabel="Testing…"
              >
                <PlugZap aria-hidden /> Test connection
              </ActionButton>
              {device.is_active && (
                <ActionButton
                  variant="secondary"
                  action={syncDevice.bind(null, device.id)}
                  pendingLabel="Starting…"
                >
                  <RefreshCw aria-hidden /> Sync now
                </ActionButton>
              )}
              <ButtonLink href={routes.modal.editDevice(device.id)} variant="secondary">
                <Pencil aria-hidden /> Edit
              </ButtonLink>
              {device.is_active ? (
                <ActionButton
                  variant="danger"
                  action={setDeviceActive.bind(null, device.id, false)}
                  confirm={{
                    title: `Retire ${device.name}?`,
                    description:
                      "The system stops talking to it. People already stored on the device can still use it: remove them first if they must not.",
                    label: "Retire",
                  }}
                >
                  Retire
                </ActionButton>
              ) : (
                <ActionButton action={setDeviceActive.bind(null, device.id, true)}>
                  Use again
                </ActionButton>
              )}
            </>
          )
        }
      />
      {device.is_active && device.status === "auth_failed" && (
        <Alert tone="critical">
          The device rejected its user name or password. Background work is paused so that the
          account is not locked. Correct the password, or run a successful connection test.
        </Alert>
      )}
      <LinkTabs
        tabs={[
          { label: "Overview", href: routes.device(device.id) },
          { label: "People", href: routes.devicePeople(device.id) },
          { label: "Sync history", href: routes.deviceSyncLogs(device.id) },
        ]}
      />
    </>
  );
}
