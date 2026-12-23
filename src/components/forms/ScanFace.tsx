"use client";

import { CircleCheck, LoaderCircle, ScanFace as ScanIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { captureFace } from "@/server-actions/devices";
import type { FaceCapture, Option } from "@/utils/types";

/** Lets a device photograph the person. The form then sends the scan's ID as `face_capture`. */
export function ScanFace({
  devices,
  error,
  onScanning,
}: {
  devices: Option[];
  error?: string[];
  onScanning: (scanning: boolean) => void;
}) {
  const [device, setDevice] = useState(devices[0].value);
  const [capture, setCapture] = useState<FaceCapture>();
  const { pending, run } = useServerAction(captureFace, setCapture);
  useEffect(() => onScanning(pending), [pending, onScanning]);

  const scan = () => {
    const form = new FormData();
    form.set("device", device);
    run(form);
  };
  const Icon = pending ? LoaderCircle : capture ? CircleCheck : ScanIcon;
  return (
    <section
      aria-label="Face scan"
      className="flex flex-col gap-4 rounded-lg bg-subtle p-4 sm:col-span-2"
    >
      {capture && <input type="hidden" name="face_capture" value={capture.id} />}
      <div className="flex items-center gap-3">
        <Icon
          aria-hidden
          className={`size-8 shrink-0 ${pending ? "animate-spin text-brand" : capture ? "text-good" : "text-muted"}`}
        />
        <div role="status" className="min-w-0 flex-1 text-sm">
          <p className="font-medium">
            {pending ? "Look at the device now" : capture ? "Person scanned" : "Scan the face first"}
          </p>
          <p className={error && !pending ? "text-critical" : "text-muted"}>
            {pending
              ? "Stand in front of its camera. This takes up to 20 seconds."
              : error
                ? error.join(" ")
                : capture
                  ? "Fill in the details, then save."
                  : "The person stands in front of the device, then you press Scan."}
          </p>
        </div>
        <Button variant={capture ? "secondary" : "primary"} onClick={scan} disabled={pending}>
          {pending ? "Scanning…" : capture ? "Scan again" : "Scan"}
        </Button>
      </div>
      {devices.length > 1 && (
        <SelectField
          label="Scan with"
          options={devices}
          value={device}
          onChange={(event) => setDevice(event.target.value)}
          disabled={pending}
        />
      )}
    </section>
  );
}
