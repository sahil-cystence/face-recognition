import Link from "next/link";
import { DataTable, TwoLines } from "@/components/common/DataTable";
import { PageHeader } from "@/components/common/PageHeader";
import { DepartmentPresence } from "@/components/dashboard/DepartmentPresence";
import { StatTile } from "@/components/dashboard/StatTile";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { routes } from "@/config/routes";
import { allDailyToday, allDevices, listDeviceEvents, listRecords } from "@/lib/queries";
import { formatDateTime, formatDay, formatTime, TIME_ZONE, today } from "@/utils/date";
import { labelOf } from "@/utils/labels";

export async function DashboardView() {
  const [daily, devices, records, unknown] = await Promise.all([
    allDailyToday(),
    allDevices(),
    listRecords({ page_size: 8 }),
    listDeviceEvents({ processing: "unknown_user", page_size: 1 }),
  ]);
  const count = (status: string) => daily.filter((row) => row.status === status).length;
  const inUse = devices.filter((device) => device.is_active);
  const online = inUse.filter((device) => device.status === "online").length;
  const arrived = daily.filter((row) => row.punches > 0).length;

  return (
    <>
      <PageHeader
        title="Today"
        description={`${formatDay(daily[0]?.date ?? today())}, times in ${TIME_ZONE}`}
      />
      {unknown.count > 0 && (
        <Alert>
          Devices reported {unknown.count} {unknown.count === 1 ? "punch" : "punches"} by people
          this system does not know.{" "}
          <Link
            href={`${routes.deviceEvents}?processing=unknown_user`}
            className="font-medium underline"
          >
            Review them
          </Link>
        </Alert>
      )}
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-5">
        <StatTile
          label="Arrived"
          value={arrived}
          note={`of ${daily.length} employees`}
          href={routes.attendance}
        />
        <StatTile
          label="Late"
          value={daily.filter((row) => row.late_minutes > 0).length}
          note="after the grace period"
          href={routes.attendance}
        />
        <StatTile
          label="Absent"
          value={count("absent")}
          note="no punch yet"
          href={routes.attendance}
        />
        <StatTile
          label="Day off"
          value={count("day_off")}
          note="not scheduled today"
          href={routes.attendance}
        />
        <StatTile
          label="Devices online"
          value={online}
          note={`of ${inUse.length} in use`}
          href={routes.devices}
        />
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-[3fr_2fr]">
        <section className="flex min-w-0 flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Latest punches</h2>
            <ButtonLink href={routes.attendanceRecords} variant="ghost" size="sm">
              View all
            </ButtonLink>
          </div>
          <DataTable
            caption="Latest punches"
            rows={records.results}
            rowKey={(row) => row.id}
            empty="No punches yet. They appear here once a device reports them."
            columns={[
              {
                header: "Employee",
                cell: (row) => (
                  <TwoLines
                    main={
                      <Link href={routes.employee(row.employee)} className="hover:underline">
                        {row.employee_name}
                      </Link>
                    }
                    sub={row.employee_code}
                  />
                ),
              },
              {
                header: "Time",
                cell: (row) => (
                  <TwoLines main={formatTime(row.occurred_at)} sub={formatDay(row.attendance_date)} />
                ),
              },
              { header: "Method", cell: (row) => labelOf(row.auth_method) },
              { header: "Device", cell: (row) => row.device_name },
            ]}
          />
        </section>
        <div className="flex min-w-0 flex-col gap-6">
          <DepartmentPresence rows={daily} />
          <Card title="Devices">
            {inUse.length ? (
              <ul className="divide-y divide-line">
                {inUse.map((device) => (
                  <li key={device.id} className="flex items-center justify-between gap-3 py-2.5">
                    <TwoLines
                      main={
                        <Link href={routes.device(device.id)} className="text-sm hover:underline">
                          {device.name}
                        </Link>
                      }
                      sub={
                        device.last_seen_at
                          ? `Last seen ${formatDateTime(device.last_seen_at)}`
                          : "Never connected"
                      }
                    />
                    <StatusBadge status={device.status} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted">No device is registered yet.</p>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
