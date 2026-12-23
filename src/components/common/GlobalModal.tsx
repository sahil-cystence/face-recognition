"use client";

import { X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { ModalContext } from "@/context/modal-context";

/** Shows an intercepted `/modal/...` route above the page it was opened from. */
export function GlobalModal({ title, children }: { title: string; children: ReactNode }) {
  const router = useRouter();
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    // Browsers force-close a dialog on a second Escape; the route has to follow.
    // The check skips the stale event of a dialog that React closed and showed again.
    const follow = () => {
      if (!element.open) router.back();
    };
    element.addEventListener("close", follow);
    element.showModal();
    return () => {
      element.removeEventListener("close", follow);
      element.close();
    };
  }, [router]);

  const close = () => dialog.current?.close();

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      className="m-auto max-h-[calc(100dvh-2rem)] w-[min(42rem,calc(100vw-2rem))] overflow-y-auto rounded-2xl border border-line bg-surface p-6 text-ink shadow-xl"
    >
      <div className="mb-5 flex items-center justify-between gap-4">
        <h2 id={titleId} className="text-lg font-semibold">
          {title}
        </h2>
        <Button variant="ghost" size="sm" aria-label="Close" onClick={close}>
          <X aria-hidden />
        </Button>
      </div>
      <ModalContext value={close}>{children}</ModalContext>
    </dialog>
  );
}
