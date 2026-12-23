import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { SyncLogsView } from "@/views/sync-logs/SyncLogsView";

export const metadata: Metadata = { title: "Sync history" };

export default function Page(props: PageProps<"/sync-logs">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <SyncLogsView searchParams={props.searchParams} />
    </Suspense>
  );
}
