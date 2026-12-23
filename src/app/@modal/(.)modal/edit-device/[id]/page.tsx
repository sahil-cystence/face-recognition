import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { EditDevice } from "@/views/modals";

export default function Page(props: PageProps<"/modal/edit-device/[id]">) {
  return (
    <GlobalModal title="Edit device">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditDevice params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
