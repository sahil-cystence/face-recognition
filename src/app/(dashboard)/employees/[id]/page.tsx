import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { EmployeeOverviewView } from "@/views/employees/EmployeeOverviewView";

export const metadata: Metadata = { title: "Employee" };

export default function Page(props: PageProps<"/employees/[id]">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <EmployeeOverviewView params={props.params} />
    </Suspense>
  );
}
