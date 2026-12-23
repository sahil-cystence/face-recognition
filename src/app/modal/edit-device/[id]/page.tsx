import type { Metadata } from "next";
import { Suspense } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { EditDevice } from "@/views/modals";

export const metadata: Metadata = { title: "Edit device" };

export default function Page(props: PageProps<"/modal/edit-device/[id]">) {
  return (
    <>
      <h1 className="mb-5 text-lg font-semibold">Edit device</h1>
      <Suspense fallback={<Skeleton className="h-64" />}>
        <EditDevice params={props.params} />
      </Suspense>
    </>
  );
}
