import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DevicePeopleView } from "@/views/devices/DevicePeopleView";

export const metadata: Metadata = { title: "People on device" };

export default function Page(props: PageProps<"/devices/[id]/people">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DevicePeopleView params={props.params} searchParams={props.searchParams} />
    </Suspense>
  );
}
