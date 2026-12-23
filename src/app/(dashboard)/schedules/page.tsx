import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { SchedulesView } from "@/views/schedules/SchedulesView";

export const metadata: Metadata = { title: "Schedules" };

export default function Page(props: PageProps<"/schedules">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <SchedulesView searchParams={props.searchParams} />
    </Suspense>
  );
}
