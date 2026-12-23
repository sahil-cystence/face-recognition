import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { EditDepartment } from "@/views/modals";

export default function Page(props: PageProps<"/modal/edit-department/[id]">) {
  return (
    <GlobalModal title="Rename department">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditDepartment params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
