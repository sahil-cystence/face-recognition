import { LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";

export function FormFooter({
  pending,
  disabled,
  label,
  onCancel,
}: {
  pending: boolean;
  disabled?: boolean;
  label: string;
  onCancel?: () => void;
}) {
  return (
    <div className="flex justify-end gap-2 sm:col-span-2">
      {onCancel && (
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      )}
      <Button type="submit" disabled={pending || disabled}>
        {pending && <LoaderCircle aria-hidden className="animate-spin" />}
        {label}
      </Button>
    </div>
  );
}
