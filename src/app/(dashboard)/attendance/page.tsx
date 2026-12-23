import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { DailyView } from "@/views/attendance/DailyView";

export const metadata: Metadata = { title: "Daily attendance" };

export default function Page(props: PageProps<"/attendance">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <DailyView searchParams={props.searchParams} />
    </Suspense>
  );
}
