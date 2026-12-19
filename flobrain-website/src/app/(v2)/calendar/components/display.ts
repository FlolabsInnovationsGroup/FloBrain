/** Display helpers shared by the calendar and meetings pages. */

import type { CalendarEventApi, CalendarEventType } from "@/lib/api/calendar";
import { parseRecurrence, shortTime } from "./eventForm";

const TYPE_COLORS: Record<CalendarEventType, string> = {
  life: "var(--fb-v2-success)",
  work: "var(--fb-v2-accent)",
  meeting: "var(--fb-v2-warning)",
};

const TYPE_LABELS: Record<CalendarEventType, string> = {
  life: "Life",
  work: "Work",
  meeting: "Meeting",
};

export function typeColor(type: CalendarEventType): string {
  return TYPE_COLORS[type] ?? TYPE_COLORS.work;
}

export function typeLabel(type: CalendarEventType): string {
  return TYPE_LABELS[type] ?? type;
}

/** "2026-12-17" -> "Thu, Dec 17, 2026" (parsed as a local date, not UTC). */
export function formatDayLabel(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  if (!year || !month || !day) return isoDate;
  return new Date(year, month - 1, day).toLocaleDateString(undefined, {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function formatTimeRange(event: Pick<CalendarEventApi, "all_day" | "start_time" | "end_time">): string {
  if (event.all_day) return "All day";
  return `${shortTime(event.start_time)} - ${shortTime(event.end_time)}`;
}

export function describeRecurrence(rule: string): string {
  const parsed = parseRecurrence(rule);
  const base =
    parsed.recurrenceFreq === "DAILY"
      ? "Repeats every day"
      : parsed.recurrenceFreq === "WEEKLY"
        ? "Repeats every week"
        : parsed.recurrenceFreq === "MONTHLY"
          ? "Repeats every month"
          : "Repeats";
  return parsed.recurrenceUntil ? `${base} until ${formatDayLabel(parsed.recurrenceUntil)}` : base;
}

/**
 * Whether the series has started (the backend only accepts attendance after
 * the first occurrence starts). Uses local time as an approximation; the
 * server makes the final decision.
 */
export function hasStarted(event: Pick<CalendarEventApi, "series_date" | "date" | "start_time">, now: Date = new Date()): boolean {
  const day = event.series_date || event.date;
  const [year, month, date] = day.split("-").map(Number);
  const [hours, minutes] = event.start_time.split(":").map(Number);
  if (!year || !month || !date) return false;
  return new Date(year, month - 1, date, hours || 0, minutes || 0) <= now;
}

/** Stable React key for an event row (occurrences of one series share an id). */
export function eventRowKey(event: Pick<CalendarEventApi, "id" | "date" | "occurrence_key">): string {
  return event.occurrence_key ?? `${event.id}:${event.date}`;
}
