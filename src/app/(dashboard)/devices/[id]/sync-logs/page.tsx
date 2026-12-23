import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DeviceSyncLogsView } from "@/views/devices/DeviceSyncLogsView";

export const metadata: Metadata = { title: "Device sync history" };

export default function Page(props: PageProps<"/devices/[id]/sync-logs">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DeviceSyncLogsView params={props.params} searchParams={props.searchParams} />
    </Suspense>
  );
}
