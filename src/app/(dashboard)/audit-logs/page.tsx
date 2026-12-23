import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { AuditLogsView } from "@/views/audit-logs/AuditLogsView";

export const metadata: Metadata = { title: "Audit log" };

export default function Page(props: PageProps<"/audit-logs">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <AuditLogsView searchParams={props.searchParams} />
    </Suspense>
  );
}
