"use client";

import { useState, type ChangeEvent } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { CheckboxField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { enrollFace, uploadFace } from "@/server-actions/credentials";
import type { Option } from "@/utils/types";

const MAX_BYTES = 5 * 1024 * 1024;

export function FaceUploadForm({ employeeId, replace }: { employeeId: number; replace: boolean }) {
  const [preview, setPreview] = useState<string>();
  const [saved, setSaved] = useState(0);
  const show = (file?: File) => {
    if (preview) URL.revokeObjectURL(preview);
    setPreview(file && URL.createObjectURL(file));
  };
  const { pending, errors, onSubmit } = useServerAction(uploadFace.bind(null, employeeId), () => {
    show();
    setSaved(saved + 1);
  });
  const choose = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file && file.size > MAX_BYTES) {
      toast.error("The photo must not be larger than 5 MB.");
      event.target.value = "";
      return show();
    }
    show(file);
  };
  return (
    // A new key empties the file input once the photo is stored.
    <form key={saved} onSubmit={onSubmit} className="flex flex-wrap items-center gap-4">
      {preview && (
        // eslint-disable-next-line @next/next/no-img-element -- A local file needs no optimizer.
        <img src={preview} alt="Chosen photo" className="size-20 rounded-lg object-cover" />
      )}
      <div className="min-w-0 flex-1">
        <input
          type="file"
          name="image"
          accept="image/jpeg,image/png"
          required
          onChange={choose}
          aria-label="Face photo"
          className="w-full text-sm file:mr-3 file:h-9 file:rounded-lg file:border file:border-line file:bg-surface file:px-3 file:font-medium file:text-ink"
        />
        <p className={`mt-1 text-xs ${errors.image ? "text-critical" : "text-muted"}`}>
          {errors.image?.join(" ") ?? "JPEG or PNG, up to 5 MB. One person, facing the camera."}
        </p>
      </div>
      <Button type="submit" disabled={pending || !preview}>
        {pending ? "Saving…" : replace ? "Replace photo" : "Save photo"}
      </Button>
    </form>
  );
}

export function FaceEnrollForm({ employeeId, devices }: { employeeId: number; devices: Option[] }) {
  const { pending, onSubmit } = useServerAction(enrollFace.bind(null, employeeId));
  const [chosen, setChosen] = useState(0);
  if (!devices.length) {
    return <p className="text-sm text-muted">Add an active device to enroll this face.</p>;
  }
  return (
    <form
      onSubmit={onSubmit}
      onChange={(event) =>
        setChosen(new FormData(event.currentTarget).getAll("devices").length)
      }
      className="flex flex-col gap-3"
    >
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Enroll this face on</legend>
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          {devices.map((device) => (
            <CheckboxField
              key={device.value}
              name="devices"
              value={device.value}
              label={device.label}
            />
          ))}
        </div>
      </fieldset>
      <Button type="submit" variant="secondary" disabled={pending || !chosen} className="self-start">
        {pending ? "Enrolling…" : "Enroll face"}
      </Button>
    </form>
  );
}
