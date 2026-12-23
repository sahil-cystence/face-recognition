"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

/** Reload the server data while a device still has work to do, slower the longer it takes. */
export function AutoRefresh({ active }: { active: boolean }) {
  const router = useRouter();
  useEffect(() => {
    if (!active) return;
    let delay = 3000;
    let timer: ReturnType<typeof setTimeout>;
    const schedule = () => {
      timer = setTimeout(() => {
        if (document.visibilityState === "visible") router.refresh();
        delay = Math.min(delay * 1.5, 30_000);
        schedule();
      }, delay);
    };
    schedule();
    return () => clearTimeout(timer);
  }, [active, router]);
  return null;
}
