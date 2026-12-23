import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DeviceOverviewView } from "@/views/devices/DeviceOverviewView";

export const metadata: Metadata = { title: "Device" };

export default function Page(props: PageProps<"/devices/[id]">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DeviceOverviewView params={props.params} />
    </Suspense>
  );
}
