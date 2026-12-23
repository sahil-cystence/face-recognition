/** All times are shown in the attendance time zone, not the browser's, so everyone sees the same. */
export const TIME_ZONE = process.env.NEXT_PUBLIC_TIME_ZONE || "UTC";

const dateTimeFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: TIME_ZONE,
  dateStyle: "medium",
  timeStyle: "short",
});
const timeFormat = new Intl.DateTimeFormat("en-GB", { timeZone: TIME_ZONE, timeStyle: "short" });
const dayFormat = new Intl.DateTimeFormat("en-GB", {
  timeZone: "UTC",
  weekday: "short",
  day: "numeric",
  month: "short",
  year: "numeric",
});

export const formatDateTime = (iso?: string | null) =>
  iso ? dateTimeFormat.format(new Date(iso)) : "–";
export const formatTime = (iso?: string | null) => (iso ? timeFormat.format(new Date(iso)) : "–");
/** For plain dates such as `attendance_date`, which must never shift with a time zone. */
export const formatDay = (day?: string | null) =>
  day ? dayFormat.format(new Date(`${day}T00:00:00Z`)) : "–";

export function formatMinutes(minutes?: number | null) {
  if (minutes == null) return "–";
  const hours = Math.floor(minutes / 60);
  return hours ? `${hours}h ${minutes % 60}m` : `${minutes}m`;
}

/** Today's date (YYYY-MM-DD) in the attendance time zone. Call it only while handling a request. */
export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: TIME_ZONE }).format();

export const isDay = (value: string) =>
  /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`));

export function addDays(day: string, amount: number) {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + amount);
  return date.toISOString().slice(0, 10);
}

function offsetAt(instant: number, timeZone: string) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone,
      hourCycle: "h23",
      year: "numeric",
      month: "numeric",
      day: "numeric",
      hour: "numeric",
      minute: "numeric",
      second: "numeric",
    })
      .formatToParts(instant)
      .map((part) => [part.type, Number(part.value)]),
  );
  return (
    Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second) -
    instant
  );
}

/** The instant at which `day` begins in a time zone, as ISO 8601 in UTC. */
export function startOfDay(day: string, timeZone = TIME_ZONE) {
  const midnight = Date.parse(`${day}T00:00:00Z`);
  const guess = midnight - offsetAt(midnight, timeZone);
  // The offset can differ between the two instants around a daylight-saving change.
  return new Date(midnight - offsetAt(guess, timeZone)).toISOString();
}

/** API filters for the `from` / `to` date inputs of a page; `to` includes the whole day. */
export function dayRange(from: string, to: string) {
  return {
    after: isDay(from) ? startOfDay(from) : undefined,
    before: isDay(to) ? startOfDay(addDays(to, 1)) : undefined,
  };
}
