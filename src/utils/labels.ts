import type { Option } from "./types";

export type Tone = "good" | "warning" | "critical" | "neutral" | "info";

export const statusBadges: Record<string, { label: string; tone: Tone }> = {
  // Daily summary
  present: { label: "Present", tone: "good" },
  incomplete: { label: "Incomplete", tone: "warning" },
  absent: { label: "Absent", tone: "critical" },
  day_off: { label: "Day off", tone: "neutral" },
  // Device connection
  unknown: { label: "Not checked", tone: "neutral" },
  online: { label: "Online", tone: "good" },
  offline: { label: "Offline", tone: "critical" },
  auth_failed: { label: "Login rejected", tone: "critical" },
  // People and credentials on a device
  pending: { label: "Pending", tone: "info" },
  synced: { label: "On device", tone: "good" },
  removing: { label: "Not yet removed", tone: "warning" },
  removed: { label: "Removed", tone: "neutral" },
  // Synchronization runs ("failed" is shared with credentials)
  queued: { label: "Queued", tone: "info" },
  running: { label: "Running", tone: "info" },
  succeeded: { label: "Succeeded", tone: "good" },
  failed: { label: "Failed", tone: "critical" },
  // Event processing
  recorded: { label: "Recorded", tone: "good" },
  failed_auth: { label: "Failed attempt", tone: "critical" },
  not_attendance: { label: "Not attendance", tone: "neutral" },
  unknown_user: { label: "Unknown person", tone: "warning" },
  repeated: { label: "Repeated", tone: "neutral" },
  invalid_time: { label: "Wrong clock", tone: "critical" },
  // People
  active: { label: "Active", tone: "good" },
  inactive: { label: "Inactive", tone: "neutral" },
};

const labels: Record<string, string> = {
  face: "Face",
  card: "Card",
  pin: "PIN",
  mixed: "Face, card or PIN",
  other: "Other",
  in: "In",
  out: "Out",
  unspecified: "Unspecified",
  netsdk: "NetSDK (live)",
  cgi: "HTTP (polled)",
  realtime: "Live",
  history: "Device history",
  bridge: "Bridge",
  manual: "Manual",
  scheduled: "Scheduled",
  reconnect: "Reconnect",
  success: "Success",
  failure: "Failure",
  admin: "Administrator",
  hr: "HR",
  viewer: "Viewer",
  integration: "Integration",
};

export const labelOf = (value: string) => statusBadges[value]?.label ?? labels[value] ?? value;
export const toOptions = (...values: string[]): Option[] =>
  values.map((value) => ({ value, label: labelOf(value) }));

export const directionModes: Option[] = [
  { value: "unspecified", label: "Single device: first punch in, last punch out" },
  { value: "entry", label: "Entry: every punch is a check-in" },
  { value: "exit", label: "Exit: every punch is a check-out" },
  { value: "device", label: "Use the direction the device reports" },
  { value: "schedule", label: "Use the employee's schedule windows" },
];

export const weekDays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
