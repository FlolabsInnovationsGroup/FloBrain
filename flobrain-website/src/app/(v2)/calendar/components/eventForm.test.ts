import { describe, expect, it } from "vitest";
import type { CalendarEventApi } from "@/lib/api/calendar";
import {
  REMINDER_PRESETS,
  buildEventPayload,
  emptyEventForm,
  formatReminder,
  formFromEvent,
  parseRecurrence,
  recurrenceRule,
  toggleReminder,
  validateEventForm,
} from "./eventForm";

const meeting: CalendarEventApi = {
  id: 2,
  title: "Sync",
  event_type: "meeting",
  date: "2026-12-24",
  start_time: "10:00:00",
  end_time: "11:00:00",
  created_at: "",
  updated_at: "",
  description: "",
  location: "",
  timezone: "Africa/Lagos",
  all_day: false,
  recurrence: "FREQ=WEEKLY;UNTIL=20270131T225959Z",
  is_recurring: true,
  series_date: "2026-12-17",
  reminders: [],
  team_id: null,
  organizer: { id: "me", name: "Me", initials: "ME" },
  is_organizer: true,
  my_response: "accepted",
  conferencing: { provider: "zoom", join_url: "https://zoom.us/j/1", meeting_id: "1", passcode: null, managed: true },
  attendee_count: 2,
  attendees: [
    { id: "me", name: "Me", initials: "ME", response_status: "accepted", is_organizer: true, attended: null, responded_at: null },
    { id: "u2", name: "Ada", initials: "A", response_status: "needs_action", is_organizer: false, attended: null, responded_at: null },
  ],
};

describe("validateEventForm", () => {
  it("requires a title and an end after the start", () => {
    const values = { ...emptyEventForm("2026-12-20"), title: "  ", startTime: "10:00", endTime: "09:00" };
    const errors = validateEventForm(values);
    expect(errors.title).toBeDefined();
    expect(errors.endTime).toMatch(/after the start/);
  });

  it("enforces backend length limits", () => {
    const values = { ...emptyEventForm("2026-12-20"), title: "x".repeat(256), description: "y".repeat(5001) };
    const errors = validateEventForm(values);
    expect(errors.title).toMatch(/255/);
    expect(errors.description).toMatch(/5000/);
  });

  it("rejects meeting links on the wrong host and requires a link for Meet/Teams", () => {
    const base = { ...emptyEventForm("2026-12-20", "meeting"), title: "Sync" };
    expect(validateEventForm({ ...base, joinUrl: "https://evil.com/j" }).joinUrl).toBeDefined();
    expect(validateEventForm({ ...base, provider: "teams" }).joinUrl).toMatch(/Paste/);
    expect(validateEventForm({ ...base, provider: "zoom" }).joinUrl).toBeUndefined();
  });

  it("skips times for all-day events", () => {
    const values = { ...emptyEventForm("2026-12-20"), title: "Off", allDay: true, startTime: "", endTime: "" };
    expect(validateEventForm(values)).toEqual({});
  });
});

describe("recurrence", () => {
  it("round-trips simple rules and keeps complex ones", () => {
    expect(parseRecurrence("FREQ=WEEKLY;UNTIL=20270131T225959Z")).toEqual({
      recurrenceFreq: "WEEKLY",
      recurrenceUntil: "2027-01-31",
      recurrenceRaw: "FREQ=WEEKLY;UNTIL=20270131T225959Z",
    });
    expect(parseRecurrence("FREQ=WEEKLY;BYDAY=MO,WE").recurrenceFreq).toBe("CUSTOM");
    expect(recurrenceRule({ ...emptyEventForm("2026-12-20"), recurrenceFreq: "DAILY", recurrenceUntil: "2027-01-05" })).toBe(
      "FREQ=DAILY;UNTIL=20270105"
    );
  });
});

describe("buildEventPayload", () => {
  it("builds a create body with invitees, provider and timezone", () => {
    const values = {
      ...emptyEventForm("2026-12-20", "meeting"),
      title: " Sync ",
      attendees: [{ id: "u2", name: "Ada" }],
      joinUrl: "https://zoom.us/j/9",
    };
    const payload = buildEventPayload(values);
    expect(payload).toMatchObject({
      title: "Sync",
      event_type: "meeting",
      date: "2026-12-20",
      start_time: "09:00",
      end_time: "10:00",
      all_day: false,
      recurrence: "",
      attendee_ids: ["u2"],
      conference_provider: "zoom",
      join_url: "https://zoom.us/j/9",
    });
    expect(typeof payload.timezone).toBe("string");
  });

  it("edits the series and leaves untouched conferencing and recurrence alone", () => {
    const initial = formFromEvent(meeting);
    expect(initial.date).toBe("2026-12-17");
    expect(initial.attendees).toEqual([{ id: "u2", name: "Ada" }]);
    const payload = buildEventPayload({ ...initial, title: "Renamed" }, initial);
    expect(payload.title).toBe("Renamed");
    expect(payload).not.toHaveProperty("conference_provider");
    expect(payload).not.toHaveProperty("join_url");
    expect(payload).not.toHaveProperty("recurrence");
    expect(payload).not.toHaveProperty("timezone");
    expect(payload.attendee_ids).toEqual(["u2"]);
  });

  it("clears the call when the provider is switched off", () => {
    const initial = formFromEvent(meeting);
    const payload = buildEventPayload({ ...initial, provider: "none" }, initial);
    expect(payload.conference_provider).toBe("none");
    expect(payload).not.toHaveProperty("join_url");
  });
});

describe("reminders and team", () => {
  it("toggles, sorts and labels reminders", () => {
    expect(toggleReminder([30], 10)).toEqual([10, 30]);
    expect(toggleReminder([10, 30], 10)).toEqual([30]);
    expect(formatReminder(0)).toBe("At start");
    expect(formatReminder(10)).toBe("10 min before");
    expect(formatReminder(90)).toBe("90 min before");
    expect(formatReminder(60)).toBe("1 hour before");
    expect(formatReminder(120)).toBe("2 hours before");
    expect(formatReminder(1440)).toBe("1 day before");
    expect(formatReminder(10080)).toBe("1 week before");
    expect(REMINDER_PRESETS).toEqual([5, 10, 15, 30, 60, 1440]);
  });

  it("validates the reminder count and range like the backend", () => {
    const base = { ...emptyEventForm("2026-12-20"), title: "Focus" };
    expect(validateEventForm({ ...base, reminders: [5, 10, 15, 30, 60] }).reminders).toBeUndefined();
    expect(validateEventForm({ ...base, reminders: [1, 2, 3, 4, 5, 6] }).reminders).toMatch(/at most 5/);
    expect(validateEventForm({ ...base, reminders: [40321] }).reminders).toMatch(/four weeks/);
    expect(validateEventForm({ ...base, reminders: [-1] }).reminders).toBeDefined();
  });

  it("sends reminders and the team on create", () => {
    const values = { ...emptyEventForm("2026-12-20"), title: "Focus", reminders: [30, 10], teamId: "7" };
    const payload = buildEventPayload(values);
    expect(payload.reminders).toEqual([10, 30]);
    expect(payload.team_id).toBe(7);
  });

  it("omits the team on create when none is picked", () => {
    const payload = buildEventPayload({ ...emptyEventForm("2026-12-20"), title: "Focus" });
    expect(payload.reminders).toEqual([]);
    expect(payload).not.toHaveProperty("team_id");
  });

  it("only sends reminders/team on edit when they changed", () => {
    const event = { ...meeting, reminders: [30, 10], team_id: 4 };
    const initial = formFromEvent(event);
    expect(initial.reminders).toEqual([10, 30]);
    expect(initial.teamId).toBe("4");

    const untouched = buildEventPayload({ ...initial, title: "Renamed" }, initial);
    expect(untouched).not.toHaveProperty("reminders");
    expect(untouched).not.toHaveProperty("team_id");

    const changed = buildEventPayload({ ...initial, reminders: [1440], teamId: "" }, initial);
    expect(changed.reminders).toEqual([1440]);
    expect(changed.team_id).toBeNull();
  });
});
