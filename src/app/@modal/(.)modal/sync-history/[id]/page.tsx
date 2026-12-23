import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { SyncHistory } from "@/views/modals";

export default function Page(props: PageProps<"/modal/sync-history/[id]">) {
  return (
    <GlobalModal title="Fetch older attendance">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <SyncHistory params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
