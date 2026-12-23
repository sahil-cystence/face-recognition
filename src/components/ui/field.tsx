import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import type { Option } from "@/utils/types";

export const controlClass =
  "h-10 w-full min-w-0 rounded-lg border border-control/60 bg-surface px-3 text-sm text-ink placeholder:text-muted/70 focus-visible:border-brand focus-visible:outline-offset-0 disabled:opacity-60 aria-invalid:border-critical";

type Extras = { label: ReactNode; hint?: ReactNode; error?: string[] };

function Field({
  id,
  label,
  hint,
  error,
  required,
  className,
  children,
}: Extras & { id: string; required?: boolean; className?: string; children: ReactNode }) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-sm font-medium">
        {label}
        {required && (
          <span aria-hidden className="text-critical">
            {" "}
            *
          </span>
        )}
      </label>
      {children}
      {(error || hint) && (
        <p id={`${id}-note`} className={cn("text-xs", error ? "text-critical" : "text-muted")}>
          {error ? error.join(" ") : hint}
        </p>
      )}
    </div>
  );
}

const describe = (id: string, { hint, error }: Omit<Extras, "label">) => ({
  id,
  "aria-invalid": error ? true : undefined,
  "aria-describedby": error || hint ? `${id}-note` : undefined,
});

export function TextField({
  label,
  hint,
  error,
  className,
  ...props
}: ComponentProps<"input"> & Extras) {
  const id = useId();
  return (
    <Field {...{ id, label, hint, error, className }} required={props.required}>
      <input className={controlClass} {...describe(id, { hint, error })} {...props} />
    </Field>
  );
}

export function SelectField({
  label,
  hint,
  error,
  className,
  options,
  emptyLabel,
  ...props
}: ComponentProps<"select"> & Extras & { options: Option[]; emptyLabel?: string }) {
  const id = useId();
  return (
    <Field {...{ id, label, hint, error, className }} required={props.required}>
      <select className={controlClass} {...describe(id, { hint, error })} {...props}>
        {emptyLabel !== undefined && <option value="">{emptyLabel}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Field>
  );
}

export function CheckboxField({
  label,
  hint,
  className,
  ...props
}: ComponentProps<"input"> & { label: ReactNode; hint?: ReactNode }) {
  return (
    <label className={cn("flex items-start gap-2.5 text-sm", className)}>
      <input type="checkbox" className="mt-0.5 size-4 accent-brand" {...props} />
      <span>
        {label}
        {hint && <span className="block text-xs text-muted">{hint}</span>}
      </span>
    </label>
  );
}
