import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { AssignEmployee } from "@/views/modals";

export const metadata: Metadata = { title: "Assign employee" };

export default function Page(props: PageProps<"/modal/assign-employee/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Assign employee</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AssignEmployee params={props.params} searchParams={props.searchParams} />
      </Suspense>
    </>
  );
}
