import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { AddSchedule } from "@/views/modals";

export const metadata: Metadata = { title: "Add schedule" };

export default function Page() {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Add schedule</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddSchedule />
      </Suspense>
    </>
  );
}
