/**
 * Pure helpers for the calendar event / meeting form: initial values,
 * client-side validation (mirrors the backend limits) and the request body.
 */

import {
  CALENDAR_LIMITS,
  joinUrlError,
  type CalendarEventApi,
  type CalendarEventPayload,
  type CalendarEventType,
  type ConferenceProvider,
} from "@/lib/api/calendar";

export type RecurrenceFreq = "" | "DAILY" | "WEEKLY" | "MONTHLY" | "CUSTOM";

export type PickedPerson = { id: string; name: string };

export type EventFormValues = {
  title: string;
  eventType: CalendarEventType;
  date: string;
  allDay: boolean;
  startTime: string;
  endTime: string;
  description: string;
  location: string;
  recurrenceFreq: RecurrenceFreq;
  /** YYYY-MM-DD or "" (no end date). */
  recurrenceUntil: string;
  /** Raw rule kept as-is when it is more complex than this form can edit. */
  recurrenceRaw: string;
  attendees: PickedPerson[];
  provider: ConferenceProvider;
  joinUrl: string;
  passcode: string;
  /** Minutes before the start, sorted and unique. */
  reminders: number[];
  /** Team id as a string, "" = no team. */
  teamId: string;
};

export type EventFormErrors = Partial<Record<keyof EventFormValues, string>>;

/** "Remind me" presets in minutes before the start. */
export const REMINDER_PRESETS: readonly number[] = [5, 10, 15, 30, 60, 24 * 60];

/** Sorted, unique copy (the backend stores reminders the same way). */
export function normalizeReminders(minutes: readonly number[]): number[] {
  return [...new Set(minutes)].sort((a, b) => a - b);
}

/** Adds or removes one reminder. */
export function toggleReminder(current: readonly number[], minutes: number): number[] {
  return current.includes(minutes)
    ? current.filter((value) => value !== minutes)
    : normalizeReminders([...current, minutes]);
}

/** 10 -> "10 min before", 60 -> "1 hour before", 1440 -> "1 day before", 0 -> "At start". */
export function formatReminder(minutes: number): string {
  if (minutes === 0) return "At start";
  const plural = (n: number, unit: string) => `${n} ${unit}${n === 1 ? "" : "s"} before`;
  if (minutes % (7 * 24 * 60) === 0) return plural(minutes / (7 * 24 * 60), "week");
  if (minutes % (24 * 60) === 0) return plural(minutes / (24 * 60), "day");
  if (minutes % 60 === 0) return plural(minutes / 60, "hour");
  return `${minutes} min before`;
}

export function toDateKey(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/** "10:00:00" -> "10:00" */
export function shortTime(value: string): string {
  return value.slice(0, 5);
}

export function browserTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined;
  } catch {
    return undefined;
  }
}

export function emptyEventForm(date: string, eventType: CalendarEventType = "work"): EventFormValues {
  return {
    title: "",
    eventType,
    date,
    allDay: false,
    startTime: "09:00",
    endTime: "10:00",
    description: "",
    location: "",
    recurrenceFreq: "",
    recurrenceUntil: "",
    recurrenceRaw: "",
    attendees: [],
    provider: eventType === "meeting" ? "zoom" : "none",
    joinUrl: "",
    passcode: "",
    reminders: [],
    teamId: "",
  };
}

/** Splits a stored RRULE into the simple form fields when it can. */
export function parseRecurrence(rule: string): Pick<EventFormValues, "recurrenceFreq" | "recurrenceUntil" | "recurrenceRaw"> {
  if (!rule) return { recurrenceFreq: "", recurrenceUntil: "", recurrenceRaw: "" };
  const parts = new Map<string, string>();
  for (const chunk of rule.split(";")) {
    const [key, value] = chunk.split("=");
    if (key && value) parts.set(key.trim().toUpperCase(), value.trim().toUpperCase());
  }
  const freq = parts.get("FREQ");
  const simpleKeys = [...parts.keys()].every((key) => key === "FREQ" || key === "UNTIL");
  if (simpleKeys && (freq === "DAILY" || freq === "WEEKLY" || freq === "MONTHLY")) {
    const until = parts.get("UNTIL");
    const untilDate = until && /^\d{8}/.test(until) ? `${until.slice(0, 4)}-${until.slice(4, 6)}-${until.slice(6, 8)}` : "";
    return { recurrenceFreq: freq, recurrenceUntil: untilDate, recurrenceRaw: rule };
  }
  return { recurrenceFreq: "CUSTOM", recurrenceUntil: "", recurrenceRaw: rule };
}

/** The RRULE value the form describes ("" = does not repeat). */
export function recurrenceRule(values: EventFormValues): string {
  if (values.recurrenceFreq === "") return "";
  if (values.recurrenceFreq === "CUSTOM") return values.recurrenceRaw;
  const parts = [`FREQ=${values.recurrenceFreq}`];
  if (values.recurrenceUntil) parts.push(`UNTIL=${values.recurrenceUntil.replace(/-/g, "")}`);
  return parts.join(";");
}

export function formFromEvent(event: CalendarEventApi): EventFormValues {
  return {
    title: event.title,
    eventType: event.event_type,
    // Editing changes the whole series, so start from its first date.
    date: event.series_date || event.date,
    allDay: event.all_day,
    startTime: shortTime(event.start_time),
    endTime: shortTime(event.end_time),
    description: event.description ?? "",
    location: event.location ?? "",
    ...parseRecurrence(event.recurrence ?? ""),
    attendees: (event.attendees ?? [])
      .filter((attendee) => !attendee.is_organizer)
      .map((attendee) => ({ id: attendee.id, name: attendee.name })),
    provider: event.conferencing?.provider ?? "none",
    joinUrl: event.conferencing?.join_url ?? "",
    passcode: event.conferencing?.passcode ?? "",
    reminders: normalizeReminders(event.reminders ?? []),
    teamId: event.team_id == null ? "" : String(event.team_id),
  };
}

export function validateEventForm(values: EventFormValues): EventFormErrors {
  const errors: EventFormErrors = {};
  const title = values.title.trim();
  if (!title) errors.title = "Give the event a name.";
  else if (title.length > CALENDAR_LIMITS.title) errors.title = `Use at most ${CALENDAR_LIMITS.title} characters.`;

  if (!/^\d{4}-\d{2}-\d{2}$/.test(values.date)) errors.date = "Pick a date.";

  if (!values.allDay) {
    if (!values.startTime) errors.startTime = "Pick a start time.";
    if (!values.endTime) errors.endTime = "Pick an end time.";
    else if (values.startTime && values.endTime <= values.startTime) errors.endTime = "End time must be after the start time.";
  }

  if (values.description.length > CALENDAR_LIMITS.description) {
    errors.description = `Use at most ${CALENDAR_LIMITS.description} characters.`;
  }
  if (values.location.trim().length > CALENDAR_LIMITS.location) {
    errors.location = `Use at most ${CALENDAR_LIMITS.location} characters.`;
  }
  if (values.recurrenceFreq && values.recurrenceFreq !== "CUSTOM" && values.recurrenceUntil && values.recurrenceUntil < values.date) {
    errors.recurrenceUntil = "The repeat end date must be on or after the start date.";
  }

  if (values.reminders.length > CALENDAR_LIMITS.reminders) {
    errors.reminders = `Add at most ${CALENDAR_LIMITS.reminders} reminders.`;
  } else if (
    values.reminders.some(
      (minutes) => !Number.isInteger(minutes) || minutes < 0 || minutes > CALENDAR_LIMITS.reminderMaxMinutes
    )
  ) {
    errors.reminders = "Reminders must be between the start time and four weeks before.";
  }
  if (values.teamId && !/^\d+$/.test(values.teamId)) errors.teamId = "Pick a team.";

  if (values.eventType === "meeting") {
    if (values.attendees.length > CALENDAR_LIMITS.attendees) {
      errors.attendees = `Invite at most ${CALENDAR_LIMITS.attendees} people.`;
    }
    const link = values.joinUrl.trim();
    if (link.length > CALENDAR_LIMITS.joinUrl) {
      errors.joinUrl = `Use at most ${CALENDAR_LIMITS.joinUrl} characters.`;
    } else if (link) {
      const problem = joinUrlError(link, values.provider);
      if (problem) errors.joinUrl = problem;
    } else if (values.provider === "google_meet" || values.provider === "teams") {
      errors.joinUrl = "Paste the meeting link.";
    }
    if (values.passcode.trim().length > CALENDAR_LIMITS.passcode) {
      errors.passcode = `Use at most ${CALENDAR_LIMITS.passcode} characters.`;
    }
  }
  return errors;
}

/**
 * The request body. With `initial` (editing), conferencing and recurrence are
 * only sent when they changed, so an untouched FloBrain-managed Zoom meeting
 * is left alone.
 */
export function buildEventPayload(values: EventFormValues, initial?: EventFormValues): CalendarEventPayload {
  const payload: CalendarEventPayload = {
    title: values.title.trim(),
    event_type: values.eventType,
    date: values.date,
    all_day: values.allDay,
    description: values.description.trim(),
    location: values.location.trim(),
  };
  if (!values.allDay) {
    payload.start_time = values.startTime;
    payload.end_time = values.endTime;
  }

  const rule = recurrenceRule(values);
  if (!initial || rule !== recurrenceRule(initial)) payload.recurrence = rule;

  if (!initial) {
    const tz = browserTimeZone();
    if (tz) payload.timezone = tz;
  }

  const reminders = normalizeReminders(values.reminders);
  if (!initial || reminders.join(",") !== normalizeReminders(initial.reminders).join(",")) {
    payload.reminders = reminders;
  }
  // Only sent when chosen/changed, so editing an event whose team you have
  // since left doesn't fail on the backend's membership check.
  if (initial ? values.teamId !== initial.teamId : values.teamId !== "") {
    payload.team_id = values.teamId ? Number(values.teamId) : null;
  }

  if (values.eventType === "meeting") {
    payload.attendee_ids = values.attendees.map((person) => person.id);
    const link = values.joinUrl.trim();
    const passcode = values.passcode.trim();
    const conferencingChanged =
      !initial ||
      initial.provider !== values.provider ||
      initial.joinUrl.trim() !== link ||
      initial.passcode.trim() !== passcode;
    if (conferencingChanged) {
      payload.conference_provider = values.provider;
      if (values.provider !== "none") {
        if (!initial || initial.joinUrl.trim() !== link || initial.provider !== values.provider) payload.join_url = link;
        payload.passcode = passcode;
      }
    }
  } else if (initial && initial.eventType === "meeting") {
    payload.attendee_ids = [];
  }
  return payload;
}
