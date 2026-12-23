import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { EmployeeAttendanceView } from "@/views/employees/EmployeeAttendanceView";

export const metadata: Metadata = { title: "Employee attendance" };

export default function Page(props: PageProps<"/employees/[id]/attendance">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <EmployeeAttendanceView params={props.params} searchParams={props.searchParams} />
    </Suspense>
  );
}
