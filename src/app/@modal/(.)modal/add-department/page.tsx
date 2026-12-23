import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { AddDepartment } from "@/views/modals";

export default function Page() {
  return (
    <GlobalModal title="Add department">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AddDepartment />
      </Suspense>
    </GlobalModal>
  );
}
