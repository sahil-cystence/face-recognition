import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { SyncHistory } from "@/views/modals";

export const metadata: Metadata = { title: "Fetch older attendance" };

export default function Page(props: PageProps<"/modal/sync-history/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Fetch older attendance</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <SyncHistory params={props.params} />
      </Suspense>
    </>
  );
}
