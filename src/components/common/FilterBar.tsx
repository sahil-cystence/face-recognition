"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useTransition } from "react";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { cn } from "@/lib/utils";
import type { Option } from "@/utils/types";

export type Filter = { name: string; label: string } & (
  | { type: "text"; placeholder?: string }
  | { type: "date" | "month"; max?: string; defaultValue?: string }
  | { type: "select"; options: Option[]; emptyLabel?: string }
);

/** Filters live in the URL, so they can be bookmarked, shared and used by the server. */
export function FilterBar({ filters }: { filters: Filter[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const url = useSearchParams().toString();
  const [pending, startTransition] = useTransition();
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const read = () => {
    const params = new URLSearchParams(url);
    return Object.fromEntries(filters.map(({ name }) => [name, params.get(name) ?? ""]));
  };
  const [values, setValues] = useState(read);
  const [knownUrl, setKnownUrl] = useState(url);
  if (url !== knownUrl) {
    // Changed by a link or the back button rather than by typing here.
    setKnownUrl(url);
    setValues(read());
  }

  useEffect(() => () => clearTimeout(timer.current), []);

  const apply = (next: Record<string, string>, delay = 0) => {
    setValues(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const query = new URLSearchParams(
        Object.entries(next).filter(([, value]) => value),
      ).toString();
      setKnownUrl(query);
      startTransition(() => router.replace(query ? `${pathname}?${query}` : pathname));
    }, delay);
  };

  return (
    <search
      aria-busy={pending}
      className={cn("flex flex-wrap items-end gap-3 transition-opacity", pending && "opacity-60")}
    >
      {filters.map((filter) => {
        const change = (value: string, delay?: number) =>
          apply({ ...values, [filter.name]: value }, delay);
        if (filter.type === "select") {
          return (
            <SelectField
              key={filter.name}
              label={filter.label}
              className="w-full sm:w-44"
              options={filter.options}
              emptyLabel={filter.emptyLabel ?? "All"}
              value={values[filter.name]}
              onChange={(event) => change(event.target.value)}
            />
          );
        }
        const isText = filter.type === "text";
        return (
          <TextField
            key={filter.name}
            label={filter.label}
            type={isText ? "search" : filter.type}
            className={cn("w-full", isText ? "sm:w-64" : "sm:w-44")}
            placeholder={isText ? filter.placeholder : undefined}
            max={isText ? undefined : filter.max}
            value={values[filter.name] || (isText ? "" : (filter.defaultValue ?? ""))}
            onChange={(event) => change(event.target.value, 350)}
          />
        );
      })}
      {Object.values(values).some(Boolean) && (
        <Button
          variant="ghost"
          onClick={() => apply(Object.fromEntries(filters.map(({ name }) => [name, ""])))}
        >
          <X aria-hidden /> Clear
        </Button>
      )}
    </search>
  );
}
