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
import {
  departmentOptions,
  getMe,
  listEmployees,
  readParams,
  scheduleOptions,
} from "@/lib/queries";
import type { SearchParams } from "@/utils/types";

export async function EmployeesView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const { search, department, schedule, is_active, page } = params;
  const [me, employees, departments, schedules] = await Promise.all([
    getMe(),
    listEmployees({ search, department, schedule, is_active, page }),
    departmentOptions(),
    scheduleOptions(),
  ]);
  return (
    <>
      <PageHeader
        title="Employees"
        actions={
          me.canManage && (
            <ButtonLink href={routes.modal.addEmployee}>
              <Plus aria-hidden /> Add employee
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
            placeholder: "Name, code, email or phone",
          },
          { name: "department", label: "Department", type: "select", options: departments },
          { name: "schedule", label: "Schedule", type: "select", options: schedules },
          {
            name: "is_active",
            label: "Status",
            type: "select",
            options: [
              { value: "true", label: "Active" },
              { value: "false", label: "Inactive" },
            ],
          },
        ]}
      />
      {employees.error && <Alert>{employees.error}</Alert>}
      <DataTable
        caption="Employees"
        rows={employees.results}
        rowKey={(row) => row.id}
        empty={
          Object.keys(params).length
            ? "No employee matches these filters."
            : "No employees yet. Add the first one to start recording attendance."
        }
        columns={[
          {
            header: "Employee",
            cell: (row) => (
              <TwoLines
                main={
                  <Link href={routes.employee(row.id)} className="hover:underline">
                    {row.full_name}
                  </Link>
                }
                sub={row.employee_code}
              />
            ),
          },
          { header: "Job title", cell: (row) => row.job_title || "–" },
          { header: "Department", cell: (row) => row.department_name ?? "–" },
          { header: "Schedule", cell: (row) => row.schedule_name ?? "–" },
          {
            header: "Status",
            cell: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} />,
          },
        ]}
      />
      <Pagination count={employees.count} params={params} />
    </>
  );
}
