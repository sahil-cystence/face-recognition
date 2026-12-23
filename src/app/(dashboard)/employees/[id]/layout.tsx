import { Suspense } from "react";
import { EmployeeHeader } from "@/components/employees/EmployeeHeader";
import { Skeleton } from "@/components/ui/skeleton";

export default function Layout({ children, params }: LayoutProps<"/employees/[id]">) {
  return (
    <>
      <Suspense fallback={<Skeleton className="h-28" />}>
        <EmployeeHeader params={params} />
      </Suspense>
      {children}
    </>
  );
}
