import type { LeaveType, Status } from "./types";

export const typeLabel: Record<LeaveType, string> = {
  annual: "Annual leave",
  sick: "Sick leave",
  unpaid: "Unpaid leave",
};

export const statusLabel: Record<Status, string> = {
  pending: "Waiting for decision",
  approved: "Approved",
  rejected: "Rejected",
  cancelled: "Cancelled",
};

// Leave dates are plain calendar days ("2026-06-01"). Reading and printing them in UTC
// stops a browser west of Greenwich from showing the day before.
export const parseDay = (day: string) => new Date(`${day}T00:00:00Z`);

const print = (day: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", ...options })
    .format(parseDay(day))
    .replace(",", "");

export const showDay = (day: string) =>
  print(day, { weekday: "short", day: "numeric", month: "short", year: "numeric" });

export function showRange(start: string, end: string) {
  if (start === end) return showDay(start);
  const sameYear = start.slice(0, 4) === end.slice(0, 4);
  const first = print(start, {
    weekday: "short",
    day: "numeric",
    month: "short",
    ...(sameYear ? {} : { year: "numeric" }),
  });
  return `${first} to ${showDay(end)}`;
}

// Moments (when something was sent or decided) are shown in the reader's own time zone.
export const showMoment = (iso: string) =>
  new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));

export const countDays = (days: number) => `${days} working ${days === 1 ? "day" : "days"}`;
export const firstName = (name: string) => name.split(" ")[0];
