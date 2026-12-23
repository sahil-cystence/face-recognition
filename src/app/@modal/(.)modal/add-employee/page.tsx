import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { AddEmployee } from "@/views/modals";

export default function Page() {
  return (
    <GlobalModal title="Add employee">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddEmployee />
      </Suspense>
    </GlobalModal>
  );
}
