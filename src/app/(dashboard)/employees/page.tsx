import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { EmployeesView } from "@/views/employees/EmployeesView";

export const metadata: Metadata = { title: "Employees" };

export default function Page(props: PageProps<"/employees">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <EmployeesView searchParams={props.searchParams} />
    </Suspense>
  );
}
