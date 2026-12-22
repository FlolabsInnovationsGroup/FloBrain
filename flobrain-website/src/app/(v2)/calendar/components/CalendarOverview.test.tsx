import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("@/lib/axios", () => ({ apiClient: { get, post, patch: vi.fn(), delete: vi.fn() } }));

import { CalendarOverview } from "./CalendarOverview";

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <CalendarOverview />
    </QueryClientProvider>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  get.mockImplementation((url: string) =>
    Promise.resolve({ data: url === "/api/calendar/todos/" ? [{ id: 1, title: "Write notes", completed: false }] : [] })
  );
});

describe("CalendarOverview", () => {
  it("loads the month, filters by type and shows todos", async () => {
    renderPage();
    expect(await screen.findByText("Write notes")).toBeInTheDocument();
    expect(await screen.findByText("Nothing scheduled this month.")).toBeInTheDocument();
    const firstCall = get.mock.calls.find(([url]) => url === "/api/calendar/events/");
    expect(firstCall?.[1].params).not.toHaveProperty("event_type");

    fireEvent.click(screen.getByRole("button", { name: "Meetings" }));
    await waitFor(() =>
      expect(get).toHaveBeenCalledWith(
        "/api/calendar/events/",
        expect.objectContaining({ params: expect.objectContaining({ event_type: "meeting" }) })
      )
    );
  });

  it("validates the new event form before posting", async () => {
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "New Event" }));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Give the event a name.")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });
});
