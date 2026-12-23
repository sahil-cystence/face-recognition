import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { AddEmployee } from "@/views/modals";

export const metadata: Metadata = { title: "Add employee" };

export default function Page() {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Add employee</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddEmployee />
      </Suspense>
    </>
  );
}
