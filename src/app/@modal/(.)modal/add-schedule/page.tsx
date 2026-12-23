import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { AddSchedule } from "@/views/modals";

export default function Page() {
  return (
    <GlobalModal title="Add schedule">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddSchedule />
      </Suspense>
    </GlobalModal>
  );
}
