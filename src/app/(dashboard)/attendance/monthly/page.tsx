import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { MonthlyView } from "@/views/attendance/MonthlyView";

export const metadata: Metadata = { title: "Monthly attendance" };

export default function Page(props: PageProps<"/attendance/monthly">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <MonthlyView searchParams={props.searchParams} />
    </Suspense>
  );
}
