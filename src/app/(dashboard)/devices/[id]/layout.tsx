import { Suspense } from "react";
import { DeviceHeader } from "@/components/devices/DeviceHeader";
import { Skeleton } from "@/components/ui/skeleton";

export default function Layout({ children, params }: LayoutProps<"/devices/[id]">) {
  return (
    <>
      <Suspense fallback={<Skeleton className="h-28" />}>
        <DeviceHeader params={params} />
      </Suspense>
      {children}
    </>
  );
}
