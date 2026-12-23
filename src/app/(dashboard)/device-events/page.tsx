import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DeviceEventsView } from "@/views/events/DeviceEventsView";

export const metadata: Metadata = { title: "Device events" };

export default function Page(props: PageProps<"/device-events">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DeviceEventsView searchParams={props.searchParams} />
    </Suspense>
  );
}
