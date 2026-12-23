import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { UpcomingMeetingApi } from "@/lib/api/calendar";

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: { get, post, patch: vi.fn(), delete: vi.fn() } }));

import { MeetingsOverview } from "./MeetingsOverview";

function meeting(overrides: Partial<UpcomingMeetingApi> = {}): UpcomingMeetingApi {
  return {
    id: 2,
    title: "Weekly sync",
    event_type: "meeting",
    date: "2026-12-24",
    start_time: "10:00:00",
    end_time: "11:00:00",
    created_at: "",
    updated_at: "",
    description: "",
    location: "",
    timezone: "UTC",
    all_day: false,
    recurrence: "FREQ=WEEKLY",
    is_recurring: true,
    series_date: "2026-12-17",
    reminders: [],
    team_id: null,
    organizer: { id: "org", name: "Olu", initials: "O" },
    is_organizer: false,
    my_response: "needs_action",
    conferencing: { provider: "zoom", join_url: "https://zoom.us/j/1", meeting_id: null, passcode: null, managed: false },
    attendee_count: 2,
    attendees: [],
    occurrence_key: "2:2026-12-24",
    occurrence_start: "2026-12-24T10:00:00+00:00",
    occurrence_end: "2026-12-24T11:00:00+00:00",
    is_live: false,
    ...overrides,
  };
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MeetingsOverview />
    </QueryClientProvider>
  );
}

beforeEach(() => vi.clearAllMocks());

describe("MeetingsOverview", () => {
  it("lists upcoming meetings and RSVPs", async () => {
    get.mockResolvedValue({ data: [meeting(), meeting({ id: 3, occurrence_key: "3:x", title: "Live one", is_live: true, conferencing: { provider: "zoom", join_url: "javascript:alert(1)", meeting_id: null, passcode: null, managed: false } })] });
    post.mockResolvedValue({ data: meeting({ my_response: "tentative" }) });
    renderPage();

    expect(await screen.findByText("Weekly sync")).toBeInTheDocument();
    expect(get).toHaveBeenCalledWith("/api/calendar/meetings/upcoming/", { params: { days: 14, limit: 50 } });
    expect(screen.getByText("Live")).toBeInTheDocument();
    // Only the safe https link is rendered.
    expect(screen.getAllByRole("link", { name: /join/i })).toHaveLength(1);

    fireEvent.click(screen.getAllByRole("button", { name: "Maybe" })[0]);
    await waitFor(() => expect(post).toHaveBeenCalledWith("/api/calendar/events/2/rsvp/", { response: "tentative" }));
  });

  it("shows the empty state and refetches for a new range", async () => {
    get.mockResolvedValue({ data: [] });
    renderPage();
    expect(await screen.findByText("No meetings in the next 14 days.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Time range"), { target: { value: "30" } });
    await waitFor(() =>
      expect(get).toHaveBeenCalledWith("/api/calendar/meetings/upcoming/", { params: { days: 30, limit: 50 } })
    );
  });

  it("shows an error state", async () => {
    get.mockRejectedValue(new Error("Network down"));
    renderPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("Network down");
  });
});
