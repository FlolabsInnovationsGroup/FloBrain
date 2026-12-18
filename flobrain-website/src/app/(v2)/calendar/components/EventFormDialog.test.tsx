import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AxiosError, AxiosHeaders } from "axios";
import type { CalendarEventApi } from "@/lib/api/calendar";

const { get, post, patch } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), patch: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: { get, post, patch, delete: vi.fn() } }));

import { EventFormDialog } from "./EventFormDialog";

const saved: CalendarEventApi = {
  id: 9,
  title: "Focus",
  event_type: "work",
  date: "2026-12-20",
  start_time: "09:00:00",
  end_time: "10:00:00",
  created_at: "",
  updated_at: "",
  description: "",
  location: "",
  timezone: "UTC",
  all_day: false,
  recurrence: "",
  is_recurring: false,
  series_date: "2026-12-20",
  reminders: [10, 1440],
  team_id: 3,
  organizer: { id: "me", name: "Me", initials: "ME" },
  is_organizer: true,
  my_response: "accepted",
  conferencing: { provider: "none", join_url: null, meeting_id: null, passcode: null, managed: false },
  attendee_count: 1,
  attendees: [],
};

function renderForm(event?: CalendarEventApi) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <EventFormDialog event={event} defaultDate="2026-12-20" onClose={vi.fn()} />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  get.mockImplementation((url: string) =>
    Promise.resolve({ data: url === "/api/teams/" ? [{ id: 3, name: "Design" }, { id: 4, name: "Ops" }] : [] })
  );
});

describe("EventFormDialog reminders and team", () => {
  it("creates an event with the picked reminders and team", async () => {
    post.mockResolvedValue({ data: saved });
    renderForm();

    fireEvent.change(screen.getByLabelText("Event Name"), { target: { value: "Focus" } });
    fireEvent.click(screen.getByRole("button", { name: "1 day before" }));
    fireEvent.click(screen.getByRole("button", { name: "10 min before" }));
    expect(screen.getByRole("button", { name: "10 min before" })).toHaveAttribute("aria-pressed", "true");
    await screen.findByRole("option", { name: "Design" });
    fireEvent.change(screen.getByLabelText("Team (optional)"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));

    await waitFor(() => expect(post).toHaveBeenCalled());
    const [url, body] = post.mock.calls[0];
    expect(url).toBe("/api/calendar/events/");
    expect(body).toMatchObject({ title: "Focus", reminders: [10, 1440], team_id: 3 });
  });

  it("caps reminders at five", () => {
    renderForm();
    for (const name of ["5 min before", "10 min before", "15 min before", "30 min before", "1 hour before"]) {
      fireEvent.click(screen.getByRole("button", { name }));
    }
    expect(screen.getByRole("button", { name: "1 day before" })).toBeDisabled();
    expect(screen.getByText("Up to 5 reminders.")).toBeInTheDocument();
  });

  it("prefills an event and only sends what changed", async () => {
    patch.mockResolvedValue({ data: saved });
    renderForm(saved);
    expect(screen.getByRole("button", { name: "10 min before" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "1 day before" })).toHaveAttribute("aria-pressed", "true");
    await screen.findByRole("option", { name: "Design" });
    expect(screen.getByLabelText("Team (optional)")).toHaveValue("3");

    fireEvent.click(screen.getByRole("button", { name: "1 day before" }));
    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    await waitFor(() => expect(patch).toHaveBeenCalled());
    const body = patch.mock.calls[0][1];
    expect(body.reminders).toEqual([10]);
    expect(body).not.toHaveProperty("team_id");
  });

  it("shows the backend team error next to the team field", async () => {
    const headers = new AxiosHeaders();
    post.mockRejectedValue(
      new AxiosError("Bad", "ERR_BAD_REQUEST", { headers }, null, {
        status: 400,
        statusText: "",
        headers,
        config: { headers },
        data: { team_id: ["Team not found."] },
      })
    );
    renderForm();
    fireEvent.change(screen.getByLabelText("Event Name"), { target: { value: "Focus" } });
    await screen.findByRole("option", { name: "Ops" });
    fireEvent.change(screen.getByLabelText("Team (optional)"), { target: { value: "4" } });
    fireEvent.click(screen.getByRole("button", { name: /save/i }));
    expect(await screen.findAllByText("Team not found.")).not.toHaveLength(0);
  });
});
