"use client";

import { useEffect } from "react";
import { Button } from "@/components/ui/button";

export function LoadError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => console.error(error), [error]);
  return (
    <div className="mx-auto max-w-md px-4 py-16 text-center">
      <h1 className="text-xl font-semibold">This page could not be loaded</h1>
      <p className="mt-2 mb-6 text-sm text-muted">
        The attendance server did not answer as expected. It may be restarting. If trying again does
        not help, tell your administrator.
      </p>
      <Button onClick={retry}>Try again</Button>
    </div>
  );
}
