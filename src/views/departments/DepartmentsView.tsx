import { Plus } from "lucide-react";
import Link from "next/link";
import { ActionButton } from "@/components/common/ActionButton";
import { DataTable } from "@/components/common/DataTable";
import { FilterBar } from "@/components/common/FilterBar";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { Alert } from "@/components/ui/alert";
import { ButtonLink } from "@/components/ui/button";
import { routes } from "@/config/routes";
import { getMe, listDepartments, readParams } from "@/lib/queries";
import { deleteDepartment } from "@/server-actions/departments";
import { formatDateTime } from "@/utils/date";
import type { Department, SearchParams } from "@/utils/types";

export async function DepartmentsView({ searchParams }: { searchParams: SearchParams }) {
  const params = await readParams(searchParams);
  const [me, departments] = await Promise.all([
    getMe(),
    listDepartments({ search: params.search, page: params.page }),
  ]);
  return (
    <>
      <PageHeader
        title="Departments"
        actions={
          me.canManage && (
            <ButtonLink href={routes.modal.addDepartment}>
              <Plus aria-hidden /> Add department
            </ButtonLink>
          )
        }
      />
      <FilterBar filters={[{ name: "search", label: "Search", type: "text" }]} />
      {departments.error && <Alert>{departments.error}</Alert>}
      <DataTable
        caption="Departments"
        rows={departments.results}
        rowKey={(row) => row.id}
        empty={params.search ? "No department matches." : "No departments yet."}
        columns={[
          {
            header: "Name",
            cell: (row) => (
              <Link
                href={`${routes.employees}?department=${row.id}`}
                className="font-medium hover:underline"
              >
                {row.name}
              </Link>
            ),
          },
          { header: "Added", cell: (row) => formatDateTime(row.created_at) },
          ...(me.canManage
            ? [
                {
                  header: "Actions",
                  cell: (row: Department) => (
                    <div className="flex gap-2">
                      <ButtonLink
                        href={routes.modal.editDepartment(row.id)}
                        variant="secondary"
                        size="sm"
                      >
                        Rename
                      </ButtonLink>
                      <ActionButton
                        variant="danger"
                        size="sm"
                        action={deleteDepartment.bind(null, row.id)}
                        confirm={{
                          title: `Delete ${row.name}?`,
                          description: "This only works while no employee belongs to it.",
                          label: "Delete",
                        }}
                      >
                        Delete
                      </ActionButton>
                    </div>
                  ),
                },
              ]
            : []),
        ]}
      />
      <Pagination count={departments.count} params={params} />
    </>
  );
}
