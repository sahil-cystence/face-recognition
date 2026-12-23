import type { Metadata } from "next";
import { Suspense } from "react";
import { PageSkeleton } from "@/components/ui/skeleton";
import { EmployeeCredentialsView } from "@/views/employees/EmployeeCredentialsView";

export const metadata: Metadata = { title: "Face, cards and PIN" };

export default function Page(props: PageProps<"/employees/[id]/credentials">) {
  return (
    <Suspense fallback={<PageSkeleton />}>
      <EmployeeCredentialsView params={props.params} />
    </Suspense>
  );
}
