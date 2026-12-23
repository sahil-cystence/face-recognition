"use server";

import { runAction, text } from "@/lib/action";
import { api, segment } from "@/lib/api";
import type { Card, Enrollment, Face, PinStatus } from "@/utils/types";

const path = (employeeId: number, rest: string) => `/employees/${segment(employeeId)}/${rest}`;

export async function uploadFace(employeeId: number, form: FormData) {
  const body = new FormData();
  body.set("image", form.get("image") ?? "");
  return runAction(
    () => api<Face>(path(employeeId, "face/"), { method: "PUT", body }),
    "Photo saved. Devices that already have this face get the new one.",
  );
}

export async function removeFace(employeeId: number) {
  return runAction(
    () => api<void>(path(employeeId, "face/"), { method: "DELETE" }),
    "Photo deleted. The face is being removed from every device.",
  );
}

export async function enrollFace(employeeId: number, form: FormData) {
  const devices = form.getAll("devices").map(Number);
  return runAction(
    () => api<Enrollment[]>(path(employeeId, "face/enroll/"), { method: "POST", body: { devices } }),
    "Enrollment started. The table below shows the outcome.",
  );
}

export async function addCard(employeeId: number, form: FormData) {
  return runAction(
    () =>
      api<Card>(path(employeeId, "cards/"), {
        method: "POST",
        body: { card_number: text(form, "card_number"), label: text(form, "label") },
      }),
    "Card added.",
  );
}

export async function removeCard(employeeId: number, cardId: number) {
  return runAction(
    () => api<void>(path(employeeId, `cards/${segment(cardId)}/`), { method: "DELETE" }),
    "Card freed. It is being removed from every device.",
  );
}

export async function setPin(employeeId: number, form: FormData) {
  return runAction(
    () =>
      api<PinStatus>(path(employeeId, "pin/"), { method: "PUT", body: { pin: text(form, "pin") } }),
    "PIN saved.",
  );
}

export async function removePin(employeeId: number) {
  return runAction(
    () => api<void>(path(employeeId, "pin/"), { method: "DELETE" }),
    "PIN deleted. It is being removed from every device.",
  );
}
