import { Suspense } from "react";
import { GlobalModal } from "@/components/common/GlobalModal";
import { Skeleton } from "@/components/ui/skeleton";
import { DeviceEventDetails } from "@/views/modals";

export default function Page(props: PageProps<"/modal/device-event/[id]">) {
  return (
    <GlobalModal title="Device event">
      <Suspense fallback={<Skeleton className="h-64" />}>
        <DeviceEventDetails params={props.params} />
      </Suspense>
    </GlobalModal>
  );
}
