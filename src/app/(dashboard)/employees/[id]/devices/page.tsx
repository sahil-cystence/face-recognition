import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { EmployeeDevicesView } from "@/views/employees/EmployeeDevicesView";

export const metadata: Metadata = { title: "Employee devices" };

export default function Page(props: PageProps<"/employees/[id]/devices">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <EmployeeDevicesView params={props.params} />
    </Suspense>
  );
}
