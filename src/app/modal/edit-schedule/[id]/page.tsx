import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { EditSchedule } from "@/views/modals";

export const metadata: Metadata = { title: "Edit schedule" };

export default function Page(props: PageProps<"/modal/edit-schedule/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Edit schedule</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditSchedule params={props.params} />
      </Suspense>
    </>
  );
}
