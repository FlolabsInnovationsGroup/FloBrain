import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { createTestQueryClient, renderWithProviders } from "@/test/render";
import { apiClient } from "@/lib/axios";
import { InternDashboardScreen } from "./InternDashboardScreen";
import { internDashboardKey, type InternDashboardApi } from "./internDashboardApi";

vi.mock("@/lib/axios", () => ({ apiClient: { get: vi.fn() } }));

const get = vi.mocked(apiClient.get);

function dashboard(overrides: Partial<InternDashboardApi> = {}): InternDashboardApi {
  return {
    hours: { completed: 42.25, target: 500, percent: 8.5, sources: { flobrain: 40, notion: 2.25 } },
    masterclasses_assigned: 3,
    tasks_this_week: { total: 5, sources: { flobrain: 3, notion: 2 } },
    tasks_in_progress: { total: 2, sources: { flobrain: 1, notion: 1 } },
    my_tasks: [
      {
        id: 7,
        source: "flobrain",
        title: "Build login form",
        status: "in_progress",
        priority: "high",
        due_date: "2026-12-20",
        project: "Portal",
        team: "Frontend",
        url: null,
        blocked: false,
        created_at: "2026-12-01T10:00:00Z",
      },
      {
        id: "notion:abc",
        source: "notion",
        title: "Write API docs",
        status: "blocked",
        notion_status: "On Hold",
        priority: null,
        due_date: null,
        project: null,
        url: "https://www.notion.so/abc",
        blocked: true,
        created_at: null,
      },
    ],
    deadlines: [
      { title: "Build login form", date: "2026-12-20", source: "flobrain", kind: "task", overdue: false },
      { title: "Old report", date: "2026-12-01", source: "notion", kind: "task", overdue: true },
    ],
    blockers: [
      {
        id: "notion:abc",
        source: "notion",
        title: "Write API docs",
        status: "blocked",
        priority: null,
        due_date: null,
        project: null,
        url: null,
        blocked: true,
        created_at: null,
      },
    ],
    teams: [{ id: 1, name: "Frontend", my_role: "intern", lead: "maria", member_count: 6 }],
    learning: {
      masterclasses_assigned: 3,
      masterclasses_not_started: 1,
      masterclasses_completed: 1,
      masterclasses_in_progress: 1,
      masterclasses_progress: 40,
      onboarding_status: null,
    },
    todos: [{ id: 11, title: "Read onboarding doc", completed: false }],
    my_time: { today_seconds: 3725, running: null },
    notion: { enabled: true, last_synced_at: null },
    ...overrides,
  };
}

function metric(label: string) {
  return within(screen.getByText(label).parentElement!);
}

function learningCard() {
  return within(
    screen.getByRole("heading", { name: "Learning Progress" }).closest("section")!
  );
}

beforeEach(() => {
  get.mockReset();
});

describe("InternDashboardScreen", () => {
  it("shows the loading skeleton while the request is pending", () => {
    get.mockReturnValue(new Promise(() => {}));
    renderWithProviders(<InternDashboardScreen />);

    expect(screen.getByText("Loading your dashboard")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveAttribute("aria-busy", "true");
    expect(get).toHaveBeenCalledWith("/api/me/intern-dashboard/");
  });

  it("renders real masterclass numbers in the KPI and learning card", async () => {
    get.mockResolvedValue({ data: dashboard() });
    renderWithProviders(<InternDashboardScreen />);

    expect(await screen.findByText("Intern Dashboard")).toBeInTheDocument();
    expect(metric("Masterclasses Assigned").getByText("3")).toBeInTheDocument();
    expect(metric("Masterclasses Assigned").getByText("1 completed")).toBeInTheDocument();

    const card = learningCard();
    expect(card.getByText("40%")).toBeInTheDocument();
    expect(card.getByRole("progressbar", { name: "Overall masterclass progress" })).toHaveAttribute(
      "aria-valuenow",
      "40"
    );
    expect(card.getByText(/1 completed · 1 in progress · 1 not started · 3 assigned/)).toBeInTheDocument();
    expect(card.getByRole("link", { name: "Open masterclasses" })).toHaveAttribute(
      "href",
      "/masterclass"
    );
  });

  it("renders the other sections from the same response", async () => {
    get.mockResolvedValue({ data: dashboard() });
    renderWithProviders(<InternDashboardScreen />);

    await screen.findByText("Intern Dashboard");
    expect(metric("Hours Completed").getByText("42.3 / 500")).toBeInTheDocument();
    expect(metric("Tasks This Week").getByText("5")).toBeInTheDocument();
    expect(metric("Tasks In Progress").getByText("2")).toBeInTheDocument();

    const table = screen.getByRole("table");
    expect(within(table).getByText("Portal")).toBeInTheDocument();
    expect(within(table).getByText("In Progress")).toBeInTheDocument();
    expect(within(table).getByText("Blocked")).toBeInTheDocument();
    expect(within(table).getByText("Dec 20, 2026")).toBeInTheDocument();

    expect(screen.getByText(/Overdue/)).toHaveTextContent("Overdue · Dec 1, 2026");
    expect(screen.getByRole("checkbox", { name: "Read onboarding doc" })).toBeDisabled();
    expect(screen.getByText("maria")).toBeInTheDocument();
    expect(screen.getByText("01:02:05")).toBeInTheDocument();
  });

  it("does not show the old dummy masterclass rows", async () => {
    get.mockResolvedValue({ data: dashboard() });
    renderWithProviders(<InternDashboardScreen />);

    await screen.findByText("Intern Dashboard");
    expect(screen.queryByText("Complete assigned masterclass")).not.toBeInTheDocument();
    expect(screen.queryByText("Masterclass completion")).not.toBeInTheDocument();
    expect(screen.queryByText("Continue the current masterclass")).not.toBeInTheDocument();
  });

  it("shows 0% and the empty copy when nothing is assigned", async () => {
    get.mockResolvedValue({
      data: dashboard({
        masterclasses_assigned: 0,
        my_tasks: [],
        deadlines: [],
        blockers: [],
        teams: [],
        todos: [],
        learning: {
          masterclasses_assigned: 0,
          masterclasses_not_started: 0,
          masterclasses_completed: 0,
          masterclasses_in_progress: 0,
          masterclasses_progress: 0,
          onboarding_status: null,
        },
      }),
    });
    renderWithProviders(<InternDashboardScreen />);

    await screen.findByText("Intern Dashboard");
    expect(metric("Masterclasses Assigned").getByText("0")).toBeInTheDocument();
    const card = learningCard();
    expect(card.getByText("0%")).toBeInTheDocument();
    expect(
      card.getByText("Your learning progress will update as you complete masterclasses.")
    ).toBeInTheDocument();
    expect(screen.getByText("No open tasks assigned to you.")).toBeInTheDocument();
    expect(screen.getByText("No blockers to display.")).toBeInTheDocument();
  });

  it("clamps an out-of-range progress value", async () => {
    get.mockResolvedValue({
      data: dashboard({
        learning: { ...dashboard().learning, masterclasses_progress: 140 },
      }),
    });
    renderWithProviders(<InternDashboardScreen />);

    expect(await screen.findByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
  });

  it("shows an error with a working retry", async () => {
    get.mockRejectedValueOnce(new Error("Network Error"));
    renderWithProviders(<InternDashboardScreen />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Couldn't load your dashboard.");

    get.mockResolvedValueOnce({ data: dashboard() });
    fireEvent.click(within(alert).getByRole("button", { name: "Retry" }));

    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
    expect(await screen.findByText("40%")).toBeInTheDocument();
  });

  it("does not call the API when a preview state is forced", () => {
    renderWithProviders(<InternDashboardScreen state="loading" />);
    expect(screen.getByText("Loading your dashboard")).toBeInTheDocument();
    expect(get).not.toHaveBeenCalled();
  });
  it("does not show a breakdown that does not add up (legacy team count only)", async () => {
    // Backend fallback when the masterclass mirror is not configured: the
    // team's Notion masterclass count, with every status count at 0.
    get.mockResolvedValue({
      data: dashboard({
        masterclasses_assigned: 5,
        learning: {
          masterclasses_assigned: 5,
          masterclasses_not_started: 0,
          masterclasses_completed: 0,
          masterclasses_in_progress: 0,
          masterclasses_progress: 0,
          onboarding_status: null,
        },
      }),
    });
    renderWithProviders(<InternDashboardScreen />);

    await screen.findByText("Intern Dashboard");
    expect(metric("Masterclasses Assigned").getByText("5")).toBeInTheDocument();
    expect(
      metric("Masterclasses Assigned").getByText("Progress not tracked yet")
    ).toBeInTheDocument();

    const card = learningCard();
    expect(card.getByText(/masterclasses assigned to your team/)).toHaveTextContent(
      "5 masterclasses assigned to your team."
    );
    expect(
      card.getByText("Progress tracking isn't available for these yet.")
    ).toBeInTheDocument();
    expect(card.queryByText(/0 completed/)).not.toBeInTheDocument();
    expect(card.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(card.queryByRole("link", { name: "Open masterclasses" })).not.toBeInTheDocument();
  });

  it("keeps the dashboard on screen when a background refetch fails", async () => {
    const client = createTestQueryClient();
    get.mockResolvedValue({ data: dashboard() });
    render(
      <QueryClientProvider client={client}>
        <InternDashboardScreen />
      </QueryClientProvider>
    );
    expect(await screen.findByText("40%")).toBeInTheDocument();

    get.mockRejectedValueOnce(new Error("Network Error"));
    await act(async () => {
      await client.refetchQueries({ queryKey: internDashboardKey });
    });

    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("Couldn't refresh. Showing the last loaded data.");
    expect(screen.queryByText("Couldn't load your dashboard.")).not.toBeInTheDocument();
    expect(learningCard().getByText("40%")).toBeInTheDocument();
    expect(metric("Masterclasses Assigned").getByText("3")).toBeInTheDocument();

    fireEvent.click(within(banner).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });
});
