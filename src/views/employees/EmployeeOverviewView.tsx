import { Card, DescriptionList } from "@/components/ui/card";
import { getEmployee } from "@/lib/queries";
import { formatDateTime, formatDay } from "@/utils/date";
import type { IdParams } from "@/utils/types";

export async function EmployeeOverviewView({ params }: { params: IdParams }) {
  const employee = await getEmployee((await params).id);
  return (
    <Card title="Details">
      <DescriptionList
        items={[
          ["Email", employee.email],
          ["Phone", employee.phone],
          ["Department", employee.department_name],
          ["Schedule", employee.schedule_name ?? "None: expected every day, never late"],
          ["Hire date", formatDay(employee.hire_date)],
          ["Added", formatDateTime(employee.created_at)],
          ...(employee.deactivated_at
            ? [["Deactivated", formatDateTime(employee.deactivated_at)] as [string, string]]
            : []),
        ]}
      />
    </Card>
  );
}
