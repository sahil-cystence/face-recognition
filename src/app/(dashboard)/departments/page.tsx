import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DepartmentsView } from "@/views/departments/DepartmentsView";

export const metadata: Metadata = { title: "Departments" };

export default function Page(props: PageProps<"/departments">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DepartmentsView searchParams={props.searchParams} />
    </Suspense>
  );
}
