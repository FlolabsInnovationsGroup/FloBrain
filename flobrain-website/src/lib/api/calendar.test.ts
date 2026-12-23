import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post, patch, del } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  del: vi.fn(),
}));

vi.mock("../axios", () => ({ apiClient: { get, post, patch, delete: del } }));

const { downloadFile } = vi.hoisted(() => ({ downloadFile: vi.fn() }));
vi.mock("./common", () => ({ downloadFile }));

import {
  createCalendarEvent,
  createTodo,
  deleteCalendarEvent,
  deleteTodo,
  downloadCalendarFeed,
  downloadEventIcs,
  fetchCalendarEvent,
  fetchCalendarEvents,
  fetchTodos,
  fetchUpcomingMeetings,
  joinUrlError,
  providerForUrl,
  recordAttendance,
  rsvpCalendarEvent,
  safeExternalUrl,
  updateCalendarEvent,
  updateTodo,
} from "./calendar";

beforeEach(() => {
  vi.clearAllMocks();
  get.mockResolvedValue({ data: [] });
  post.mockResolvedValue({ data: { id: 1 } });
  patch.mockResolvedValue({ data: { id: 1 } });
  del.mockResolvedValue({ data: undefined });
});

describe("calendar events API", () => {
  it("lists events with month and event_type (legacy signature)", async () => {
    await fetchCalendarEvents("2026-12", "work");
    expect(get).toHaveBeenCalledWith("/api/calendar/events/", { params: { month: "2026-12", event_type: "work" } });
  });

  it("lists events with a from/to range", async () => {
    await fetchCalendarEvents({ from: "2026-12-01", to: "2026-12-31", eventType: "meeting" });
    expect(get).toHaveBeenCalledWith("/api/calendar/events/", {
      params: { from: "2026-12-01", to: "2026-12-31", event_type: "meeting" },
    });
  });

  it("gets, creates, updates and deletes an event", async () => {
    await fetchCalendarEvent(7);
    expect(get).toHaveBeenCalledWith("/api/calendar/events/7/");

    const body = { title: "Sync", event_type: "meeting" as const, date: "2026-12-20", attendee_ids: ["u1"] };
    await createCalendarEvent(body);
    expect(post).toHaveBeenCalledWith("/api/calendar/events/", body);

    await updateCalendarEvent(7, { title: "New" });
    expect(patch).toHaveBeenCalledWith("/api/calendar/events/7/", { title: "New" });

    await deleteCalendarEvent(7);
    expect(del).toHaveBeenCalledWith("/api/calendar/events/7/");
  });

  it("posts RSVP and attendance bodies in the backend shape", async () => {
    await rsvpCalendarEvent(3, "tentative");
    expect(post).toHaveBeenCalledWith("/api/calendar/events/3/rsvp/", { response: "tentative" });

    await recordAttendance(3, [{ user_id: "u1", attended: true }, { user_id: "u2", attended: null }]);
    expect(post).toHaveBeenCalledWith("/api/calendar/events/3/attendance/", {
      attendees: [
        { user_id: "u1", attended: true },
        { user_id: "u2", attended: null },
      ],
    });
  });

  it("fetches upcoming meetings with days and limit", async () => {
    await fetchUpcomingMeetings(30, 5);
    expect(get).toHaveBeenCalledWith("/api/calendar/meetings/upcoming/", { params: { days: 30, limit: 5 } });
  });

  it("downloads .ics files through the authenticated helper", async () => {
    await downloadEventIcs(9);
    expect(downloadFile).toHaveBeenCalledWith("/api/calendar/events/9/ics/", "event-9.ics");
    await downloadCalendarFeed({ from: "2026-12-01", to: "2026-12-31" });
    expect(downloadFile).toHaveBeenCalledWith("/api/calendar/events/feed.ics", "flobrain-calendar.ics", {
      from: "2026-12-01",
      to: "2026-12-31",
    });
  });
});

describe("todos API", () => {
  it("hits the todo endpoints", async () => {
    await fetchTodos();
    expect(get).toHaveBeenCalledWith("/api/calendar/todos/");
    await createTodo({ title: "Write" });
    expect(post).toHaveBeenCalledWith("/api/calendar/todos/", { title: "Write" });
    await updateTodo(2, { completed: true });
    expect(patch).toHaveBeenCalledWith("/api/calendar/todos/2/", { completed: true });
    await deleteTodo(2);
    expect(del).toHaveBeenCalledWith("/api/calendar/todos/2/");
  });
});

describe("link helpers", () => {
  it("detects the provider from the host", () => {
    expect(providerForUrl("https://us02web.zoom.us/j/1")).toBe("zoom");
    expect(providerForUrl("https://meet.google.com/abc")).toBe("google_meet");
    expect(providerForUrl("https://evil.com/zoom.us")).toBeNull();
  });

  it("validates pasted join links like the backend", () => {
    expect(joinUrlError("https://zoom.us/j/1", "zoom")).toBeNull();
    expect(joinUrlError("http://zoom.us/j/1", "zoom")).toMatch(/https/);
    expect(joinUrlError("https://user:pw@zoom.us/j/1", "zoom")).toMatch(/credentials/);
    expect(joinUrlError("https://zoom.us:8443/j/1", "zoom")).toMatch(/port/);
    expect(joinUrlError("https://sub.meet.google.com/x", "google_meet")).toMatch(/isn't a Google Meet link/);
    expect(joinUrlError("https://example.com/x", "none")).toMatch(/Pick the meeting provider/);
    expect(joinUrlError("not a url", "zoom")).toMatch(/valid/);
  });

  it("only allows http(s) links to be opened", () => {
    expect(safeExternalUrl("https://zoom.us/j/1")).toBe("https://zoom.us/j/1");
    expect(safeExternalUrl("javascript:alert(1)")).toBeNull();
    expect(safeExternalUrl("data:text/html,hi")).toBeNull();
    expect(safeExternalUrl(null)).toBeNull();
  });
});
