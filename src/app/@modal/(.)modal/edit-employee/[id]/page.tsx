import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { EditEmployee } from "@/views/modals";

export default function Page(props: PageProps<"/modal/edit-employee/[id]">) {
  return (
    <GlobalModal title="Edit employee">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditEmployee params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
