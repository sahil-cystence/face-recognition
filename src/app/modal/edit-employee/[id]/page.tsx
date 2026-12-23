import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { EditEmployee } from "@/views/modals";

export const metadata: Metadata = { title: "Edit employee" };

export default function Page(props: PageProps<"/modal/edit-employee/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Edit employee</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditEmployee params={props.params} />
      </Suspense>
    </>
  );
}
