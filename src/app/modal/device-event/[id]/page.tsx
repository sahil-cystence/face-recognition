import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { DeviceEventDetails } from "@/views/modals";

export const metadata: Metadata = { title: "Device event" };

export default function Page(props: PageProps<"/modal/device-event/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Device event</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <DeviceEventDetails params={props.params} />
      </Suspense>
    </>
  );
}
