import type { ReactNode } from "react";

/** The full-page version of a modal, shown when its URL is opened directly. */
export default function Layout({ children }: { children: ReactNode }) {
  return (
    <main className="mx-auto w-full max-w-2xl px-4 py-10">
      <div className="rounded-2xl border border-line bg-surface p-6">{children}</div>
    </main>
  );
}
