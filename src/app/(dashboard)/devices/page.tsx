import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DevicesView } from "@/views/devices/DevicesView";

export const metadata: Metadata = { title: "Devices" };

export default function Page(props: PageProps<"/devices">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DevicesView searchParams={props.searchParams} />
    </Suspense>
  );
}
