"use client";

import { useRef, type ComponentProps, type ReactNode } from "react";
import { LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useServerAction } from "@/hooks/use-server-action";
import type { ActionResult } from "@/utils/types";

type Props = Omit<ComponentProps<typeof Button>, "onClick"> & {
  /** A Server Action with its arguments already bound. */
  action: () => Promise<ActionResult<unknown>>;
  pendingLabel?: string;
  /** Ask first. Use it for anything that takes access or data away. */
  confirm?: { title: string; description: ReactNode; label: string };
};

export function ActionButton({ action, pendingLabel, confirm, children, ...props }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { pending, run } = useServerAction(
    () => action(),
    () => dialog.current?.close(),
  );
  const spinner = <LoaderCircle aria-hidden className="animate-spin" />;

  return (
    <>
      <Button
        {...props}
        disabled={pending || props.disabled}
        onClick={() => (confirm ? dialog.current?.showModal() : run())}
      >
        {pending ? (
          <>
            {spinner} {pendingLabel ?? children}
          </>
        ) : (
          children
        )}
      </Button>
      {confirm && (
        <dialog
          ref={dialog}
          aria-label={confirm.title}
          className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded-2xl border border-line bg-surface p-6 text-left text-sm whitespace-normal text-ink shadow-xl"
        >
          <h2 className="text-base font-semibold">{confirm.title}</h2>
          <div className="mt-2 text-muted">{confirm.description}</div>
          <div className="mt-6 flex justify-end gap-2">
            <Button variant="secondary" onClick={() => dialog.current?.close()}>
              Cancel
            </Button>
            <Button variant="danger" disabled={pending} onClick={() => run()}>
              {pending && spinner} {confirm.label}
            </Button>
          </div>
        </dialog>
      )}
    </>
  );
}
