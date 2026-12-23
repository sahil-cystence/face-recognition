import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { AssignEmployee } from "@/views/modals";

export default function Page(props: PageProps<"/modal/assign-employee/[id]">) {
  return (
    <GlobalModal title="Assign employee">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <AssignEmployee params={props.params} searchParams={props.searchParams} />
      </Suspense>
    </GlobalModal>
  );
}
