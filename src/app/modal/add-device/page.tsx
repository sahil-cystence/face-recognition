import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { AddDevice } from "@/views/modals";

export const metadata: Metadata = { title: "Add device" };

export default function Page() {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Add device</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddDevice />
      </Suspense>
    </>
  );
}
