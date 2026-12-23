"use client";

import { useRouter } from "next/navigation";
import { createContext, useContext } from "react";

/** Closes the surrounding modal; `null` when a form is opened as a full page. */
export const ModalContext = createContext<(() => void) | null>(null);

/** Leave a form: close its modal, or go to `fallback` when the URL was opened directly. */
export function useCloseForm(fallback: string) {
  const close = useContext(ModalContext);
  const router = useRouter();
  return close ?? (() => router.push(fallback));
}

/**
 * Go from a form to another page. A modal is closed first: leaving an intercepted route directly
 * makes Next.js reload the next modal's page as soon as that one saves something.
 */
export function useLeaveForm() {
  const close = useContext(ModalContext);
  const router = useRouter();
  return (href: string) => {
    if (!close) return router.replace(href);
    window.addEventListener("popstate", () => router.push(href), { once: true });
    close();
  };
}
