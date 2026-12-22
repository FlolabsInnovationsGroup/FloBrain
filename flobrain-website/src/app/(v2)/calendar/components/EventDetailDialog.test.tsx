import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AxiosError, AxiosHeaders } from "axios";
import type { CalendarEventApi } from "@/lib/api/calendar";

const { get, post, del } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), del: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: { get, post, patch: vi.fn(), delete: del } }));

import { EventDetailDialog } from "./EventDetailDialog";

function makeEvent(overrides: Partial<CalendarEventApi> = {}): CalendarEventApi {
  return {
    id: 5,
    title: "Design review",
    event_type: "meeting",
    date: "2026-12-10",
    start_time: "10:00:00",
    end_time: "11:00:00",
    created_at: "",
    updated_at: "",
    description: "<b>Agenda</b>",
    location: "",
    timezone: "UTC",
    all_day: false,
    recurrence: "",
    is_recurring: false,
    series_date: "2026-12-10",
    reminders: [],
    team_id: null,
    organizer: { id: "org", name: "Olu", initials: "O" },
    is_organizer: false,
    my_response: "needs_action",
    conferencing: { provider: "zoom", join_url: "https://zoom.us/j/1", meeting_id: null, passcode: "123", managed: false },
    attendee_count: 2,
    attendees: [
      { id: "org", name: "Olu", initials: "O", response_status: "accepted", is_organizer: true, attended: null, responded_at: null },
      { id: "u2", name: "Ada", initials: "A", response_status: "needs_action", is_organizer: false, attended: null, responded_at: null },
    ],
    ...overrides,
  };
}

function renderDialog(event: CalendarEventApi) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  get.mockResolvedValue({ data: event });
  return render(
    <QueryClientProvider client={client}>
      <EventDetailDialog event={event} onClose={vi.fn()} onEdit={vi.fn()} />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("EventDetailDialog", () => {
  it("lets an invitee RSVP and renders text and links safely", async () => {
    const event = makeEvent();
    post.mockResolvedValue({ data: { ...event, my_response: "accepted" } });
    renderDialog(event);
    // After the RSVP the server returns the updated event on refetch too.
    get.mockResolvedValue({ data: { ...event, my_response: "accepted" } });

    expect(screen.getByText("<b>Agenda</b>")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /join meeting/i })).toHaveAttribute("href", "https://zoom.us/j/1");
    expect(screen.queryByRole("button", { name: /edit/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Accept" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/api/calendar/events/5/rsvp/", { response: "accepted" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Accept" })).toHaveAttribute("aria-pressed", "true"));
  });

  it("does not render a link for a non-http join URL", () => {
    const event = makeEvent({
      conferencing: { provider: "zoom", join_url: "javascript:alert(1)", meeting_id: null, passcode: null, managed: false },
    });
    renderDialog(event);
    expect(screen.queryByRole("link", { name: /join meeting/i })).not.toBeInTheDocument();
  });

  it("lets the organizer record attendance after the meeting started", async () => {
    const event = makeEvent({ is_organizer: true, my_response: "accepted", series_date: "2020-01-01", date: "2020-01-01" });
    post.mockResolvedValue({ data: event });
    renderDialog(event);

    fireEvent.click(screen.getByRole("button", { name: "Present" }));
    fireEvent.click(screen.getByRole("button", { name: "Save attendance" }));
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith("/api/calendar/events/5/attendance/", {
        attendees: [{ user_id: "u2", attended: true }],
      })
    );
  });

  it("shows the backend 403 message when delete is refused", async () => {
    const event = makeEvent({ is_organizer: true, my_response: "accepted" });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    del.mockRejectedValue(
      new AxiosError("Forbidden", "ERR_BAD_REQUEST", undefined, undefined, {
        status: 403,
        statusText: "Forbidden",
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: "Only the organizer can delete this event. Decline it instead." },
      })
    );
    renderDialog(event);
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only the organizer can delete this event.");
  });

  it("shows reminders and the team name", async () => {
    const event = makeEvent({ reminders: [1440, 10], team_id: 3 });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    get.mockImplementation((url: string) =>
      Promise.resolve({ data: url === "/api/teams/" ? [{ id: 3, name: "Design" }] : event })
    );
    render(
      <QueryClientProvider client={client}>
        <EventDetailDialog event={event} onClose={vi.fn()} onEdit={vi.fn()} />
      </QueryClientProvider>
    );
    expect(screen.getByText("Reminders: 10 min before, 1 day before")).toBeInTheDocument();
    expect(await screen.findByText("Team: Design")).toBeInTheDocument();
  });

  it("does not load teams or show reminders when the event has none", () => {
    renderDialog(makeEvent());
    expect(screen.queryByText(/Reminders:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Team:/)).not.toBeInTheDocument();
    expect(get).not.toHaveBeenCalledWith("/api/teams/");
  });
});
