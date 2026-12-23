import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { EditSchedule } from "@/views/modals";

export default function Page(props: PageProps<"/modal/edit-schedule/[id]">) {
  return (
    <GlobalModal title="Edit schedule">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditSchedule params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
