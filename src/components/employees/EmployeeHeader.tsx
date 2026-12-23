import { Pencil } from "lucide-react";
import { ActionButton } from "@/components/common/ActionButton";
import { LinkTabs } from "@/components/common/LinkTabs";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getEmployee, getMe } from "@/lib/queries";
import { setEmployeeActive } from "@/server-actions/employees";
import type { IdParams } from "@/utils/types";

export async function EmployeeHeader({ params }: { params: IdParams }) {
  const { id } = await params;
  const [me, employee] = await Promise.all([getMe(), getEmployee(id)]);
  return (
    <>
      <PageHeader
        title={employee.full_name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            {employee.employee_code}
            {employee.job_title && <span>· {employee.job_title}</span>}
            <StatusBadge status={employee.is_active ? "active" : "inactive"} />
          </span>
        }
        actions={
          me.canManage && (
            <>
              <ButtonLink href={routes.modal.editEmployee(employee.id)} variant="secondary">
                <Pencil aria-hidden /> Edit
              </ButtonLink>
              {employee.is_active ? (
                <ActionButton
                  variant="danger"
                  action={setEmployeeActive.bind(null, employee.id, false)}
                  confirm={{
                    title: `Deactivate ${employee.full_name}?`,
                    description:
                      "Their face, cards and PIN are removed from every device, so they can no longer enter. Attendance history is kept.",
                    label: "Deactivate",
                  }}
                >
                  Deactivate
                </ActionButton>
              ) : (
                <ActionButton
                  variant="secondary"
                  action={setEmployeeActive.bind(null, employee.id, true)}
                >
                  Reactivate
                </ActionButton>
              )}
            </>
          )
        }
      />
      <LinkTabs
        tabs={[
          { label: "Overview", href: routes.employee(employee.id) },
          { label: "Face, cards and PIN", href: routes.employeeCredentials(employee.id) },
          { label: "Devices", href: routes.employeeDevices(employee.id) },
          { label: "Attendance", href: routes.employeeAttendance(employee.id) },
        ]}
      />
    </>
  );
}
