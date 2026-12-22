/**
 * Calendar, meetings and to-dos: /api/calendar/...
 * Shapes follow calendar_app/serializers.py (event_data) and views.py.
 */

import { apiClient } from "../axios";
import { downloadFile } from "./common";

// ─── Types ────────────────────────────────────────────────────────────────────

export type CalendarEventType = "life" | "work" | "meeting";
export type ConferenceProvider = "none" | "zoom" | "google_meet" | "teams";
export type RsvpResponse = "accepted" | "declined" | "tentative";
export type AttendeeResponse = RsvpResponse | "needs_action";

export type EventPersonApi = {
  id: string;
  name: string;
  initials: string;
};

export type EventAttendeeApi = EventPersonApi & {
  response_status: AttendeeResponse;
  is_organizer: boolean;
  /** null = not recorded yet. */
  attended: boolean | null;
  responded_at: string | null;
};

export type EventConferencingApi = {
  provider: ConferenceProvider;
  join_url: string | null;
  meeting_id: string | null;
  passcode: string | null;
  /** True when FloBrain created the Zoom meeting itself. */
  managed: boolean;
};

export type CalendarEventApi = {
  id: number;
  title: string;
  event_type: CalendarEventType;
  /** Local date (YYYY-MM-DD); the occurrence date when the list is expanded. */
  date: string;
  /** Wall-clock HH:MM:SS in `timezone`. */
  start_time: string;
  end_time: string;
  created_at: string;
  updated_at: string;
  description: string;
  location: string;
  timezone: string;
  all_day: boolean;
  /** RRULE value without the "RRULE:" prefix, or "". */
  recurrence: string;
  is_recurring: boolean;
  /** First date of the series. */
  series_date: string;
  reminders: number[];
  team_id: number | null;
  organizer: EventPersonApi;
  is_organizer: boolean;
  my_response: AttendeeResponse | null;
  conferencing: EventConferencingApi;
  attendee_count: number;
  attendees: EventAttendeeApi[];
  /** Present when the list was expanded with ?month / ?date / ?from&to. */
  occurrence_key?: string;
  occurrence_start?: string;
  occurrence_end?: string;
  /** Returned by create / update when the provider call failed. */
  conferencing_error?: string | null;
};

export type UpcomingMeetingApi = CalendarEventApi & {
  occurrence_key: string;
  occurrence_start: string;
  occurrence_end: string;
  is_live: boolean;
};

/** Body for POST /events/ and PATCH /events/{id}/ (EventWriteSerializer). */
export type CalendarEventPayload = {
  title: string;
  event_type?: CalendarEventType;
  date: string;
  start_time?: string;
  end_time?: string;
  all_day?: boolean;
  timezone?: string;
  description?: string;
  location?: string;
  recurrence?: string;
  reminders?: number[];
  team_id?: number | null;
  attendee_ids?: string[];
  conference_provider?: ConferenceProvider;
  join_url?: string;
  passcode?: string;
};

export type AttendanceMark = { user_id: string; attended: boolean | null };

export type CalendarEventQuery = {
  month?: string;
  date?: string;
  from?: string;
  to?: string;
  eventType?: CalendarEventType;
};

export type TodoApi = {
  id: number;
  title: string;
  completed: boolean;
  created_at: string;
  updated_at: string;
};

export type TodoPayload = { title: string };
export type TodoUpdatePayload = { title?: string; completed?: boolean };

// ─── Backend limits (calendar_app/serializers.py) ─────────────────────────────

export const CALENDAR_LIMITS = {
  title: 255,
  description: 5000,
  location: 255,
  joinUrl: 500,
  passcode: 32,
  attendees: 200,
  todoTitle: 255,
  /** calendar_app/serializers.py MAX_REMINDERS / MAX_REMINDER_MINUTES (four weeks). */
  reminders: 5,
  reminderMaxMinutes: 4 * 7 * 24 * 60,
} as const;

// ─── Query keys ───────────────────────────────────────────────────────────────

export const calendarKeys = {
  all: ["v2", "calendar"] as const,
  events: ["v2", "calendar", "events"] as const,
  eventList: (query: CalendarEventQuery) => ["v2", "calendar", "events", "list", query] as const,
  event: (id: number) => ["v2", "calendar", "events", "detail", id] as const,
  upcoming: (days: number, limit: number) => ["v2", "calendar", "events", "upcoming", days, limit] as const,
  todos: ["v2", "calendar", "todos"] as const,
};

// ─── Events ───────────────────────────────────────────────────────────────────

/** GET /api/calendar/events/ — events you organize or are invited to. */
export async function fetchCalendarEvents(
  monthOrQuery?: string | CalendarEventQuery,
  eventType?: CalendarEventType
): Promise<CalendarEventApi[]> {
  const query: CalendarEventQuery =
    typeof monthOrQuery === "string" ? { month: monthOrQuery, eventType } : { ...monthOrQuery, ...(eventType ? { eventType } : {}) };
  const params: Record<string, string> = {};
  if (query.month) params.month = query.month;
  if (query.date) params.date = query.date;
  if (query.from) params.from = query.from;
  if (query.to) params.to = query.to;
  if (query.eventType) params.event_type = query.eventType;
  const { data } = await apiClient.get<CalendarEventApi[]>("/api/calendar/events/", { params });
  return data;
}

/** GET /api/calendar/events/{id}/ */
export async function fetchCalendarEvent(id: number): Promise<CalendarEventApi> {
  const { data } = await apiClient.get<CalendarEventApi>(`/api/calendar/events/${id}/`);
  return data;
}

/** POST /api/calendar/events/ */
export async function createCalendarEvent(payload: CalendarEventPayload): Promise<CalendarEventApi> {
  const { data } = await apiClient.post<CalendarEventApi>("/api/calendar/events/", payload);
  return data;
}

/** PATCH /api/calendar/events/{id}/ — organizer only (403 otherwise). */
export async function updateCalendarEvent(
  id: number,
  payload: Partial<CalendarEventPayload>
): Promise<CalendarEventApi> {
  const { data } = await apiClient.patch<CalendarEventApi>(`/api/calendar/events/${id}/`, payload);
  return data;
}

/** DELETE /api/calendar/events/{id}/ — organizer only (403 otherwise). */
export async function deleteCalendarEvent(id: number): Promise<void> {
  await apiClient.delete(`/api/calendar/events/${id}/`);
}

/** POST /api/calendar/events/{id}/rsvp/ — invitees only. */
export async function rsvpCalendarEvent(id: number, response: RsvpResponse): Promise<CalendarEventApi> {
  const { data } = await apiClient.post<CalendarEventApi>(`/api/calendar/events/${id}/rsvp/`, { response });
  return data;
}

/** POST /api/calendar/events/{id}/attendance/ — organizer only, once the meeting has started. */
export async function recordAttendance(id: number, attendees: AttendanceMark[]): Promise<CalendarEventApi> {
  const { data } = await apiClient.post<CalendarEventApi>(`/api/calendar/events/${id}/attendance/`, { attendees });
  return data;
}

/** GET /api/calendar/events/{id}/ics/ — saves the event as an .ics file. */
export function downloadEventIcs(id: number): Promise<void> {
  return downloadFile(`/api/calendar/events/${id}/ics/`, `event-${id}.ics`);
}

/** GET /api/calendar/events/feed.ics?from=&to= — saves your calendar as one .ics file. */
export function downloadCalendarFeed(range?: { from: string; to: string }): Promise<void> {
  return downloadFile("/api/calendar/events/feed.ics", "flobrain-calendar.ics", range ? { ...range } : undefined);
}

/** GET /api/calendar/meetings/upcoming/?days=&limit= (days 1–90, limit 1–50). */
export async function fetchUpcomingMeetings(days = 14, limit = 10): Promise<UpcomingMeetingApi[]> {
  const { data } = await apiClient.get<UpcomingMeetingApi[]>("/api/calendar/meetings/upcoming/", {
    params: { days, limit },
  });
  return data;
}

// ─── To-dos ───────────────────────────────────────────────────────────────────

/** GET /api/calendar/todos/ */
export async function fetchTodos(): Promise<TodoApi[]> {
  const { data } = await apiClient.get<TodoApi[]>("/api/calendar/todos/");
  return data;
}

/** POST /api/calendar/todos/ */
export async function createTodo(payload: TodoPayload): Promise<TodoApi> {
  const { data } = await apiClient.post<TodoApi>("/api/calendar/todos/", payload);
  return data;
}

/** PATCH /api/calendar/todos/{id}/ */
export async function updateTodo(id: number, payload: TodoUpdatePayload): Promise<TodoApi> {
  const { data } = await apiClient.patch<TodoApi>(`/api/calendar/todos/${id}/`, payload);
  return data;
}

/** DELETE /api/calendar/todos/{id}/ */
export async function deleteTodo(id: number): Promise<void> {
  await apiClient.delete(`/api/calendar/todos/${id}/`);
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const PROVIDER_HOSTS: Record<Exclude<ConferenceProvider, "none">, readonly string[]> = {
  zoom: ["zoom.us"],
  google_meet: ["meet.google.com"],
  teams: ["teams.microsoft.com", "teams.live.com"],
};

export const PROVIDER_LABELS: Record<ConferenceProvider, string> = {
  none: "No video call",
  zoom: "Zoom",
  google_meet: "Google Meet",
  teams: "Microsoft Teams",
};

function hostMatches(provider: Exclude<ConferenceProvider, "none">, host: string): boolean {
  return PROVIDER_HOSTS[provider].some(
    (allowed) => host === allowed || (provider === "zoom" && host.endsWith(`.${allowed}`))
  );
}

/** The provider whose domain serves `url` (mirrors conferencing.provider_for_url). */
export function providerForUrl(url: string): Exclude<ConferenceProvider, "none"> | null {
  let host: string;
  try {
    host = new URL(url).hostname.toLowerCase();
  } catch {
    return null;
  }
  for (const provider of Object.keys(PROVIDER_HOSTS) as Exclude<ConferenceProvider, "none">[]) {
    if (hostMatches(provider, host)) return provider;
  }
  return null;
}

/**
 * Client-side check of a pasted join link (mirrors conferencing.validate_join_url).
 * Returns an error message, or null when the link is acceptable.
 */
export function joinUrlError(url: string, provider: ConferenceProvider): string | null {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return "Enter a valid https:// meeting link.";
  }
  if (parsed.protocol !== "https:") return "Meeting links must use https://.";
  if (parsed.username || parsed.password) return "Meeting links can't contain credentials.";
  if (parsed.port && parsed.port !== "443") return "Meeting links can't use a custom port.";
  const effective = provider === "none" ? providerForUrl(url) : provider;
  if (!effective) return "Pick the meeting provider (Zoom, Google Meet or Teams).";
  if (!hostMatches(effective, parsed.hostname.toLowerCase())) {
    return `This link isn't a ${PROVIDER_LABELS[effective]} link (${PROVIDER_HOSTS[effective].join(", ")}).`;
  }
  return null;
}

/** The URL if it is a safe http(s) link to open, else null. Never open anything else. */
export function safeExternalUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}
