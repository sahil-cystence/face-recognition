import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { AddDevice } from "@/views/modals";

export default function Page() {
  return (
    <GlobalModal title="Add device">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddDevice />
      </Suspense>
    </GlobalModal>
  );
}
