import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { RecordsView } from "@/views/attendance/RecordsView";

export const metadata: Metadata = { title: "Punches" };

export default function Page(props: PageProps<"/attendance/records">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <RecordsView searchParams={props.searchParams} />
    </Suspense>
  );
}
