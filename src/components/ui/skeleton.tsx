import { cn } from "@/lib/utils";

export const Skeleton = ({ className }: { className?: string }) => (
  <div aria-hidden className={cn("animate-pulse rounded-lg bg-subtle", className)} />
);

export const PageSkeleton = () => (
  <div role="status" aria-label="Loading" className="flex flex-col gap-5">
    <Skeleton className="h-8 w-56" />
    <Skeleton className="h-10" />
    <Skeleton className="h-80" />
  </div>
);
