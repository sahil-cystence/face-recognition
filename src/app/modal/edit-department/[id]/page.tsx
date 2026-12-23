import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { EditDepartment } from "@/views/modals";

export const metadata: Metadata = { title: "Rename department" };

export default function Page(props: PageProps<"/modal/edit-department/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Rename department</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditDepartment params={props.params} />
      </Suspense>
    </>
  );
}
