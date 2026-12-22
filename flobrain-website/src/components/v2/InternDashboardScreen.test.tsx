import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { InternDashboardScreen } from "./InternDashboardScreen";
import { fetchInternDashboard, type InternDashboardApi } from "@/lib/api/leadership";
import { updateTodo } from "@/lib/api/calendar";

vi.mock("@/lib/api/leadership", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/leadership")>();
  return { ...actual, fetchInternDashboard: vi.fn() };
});
vi.mock("@/lib/api/calendar", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/calendar")>();
  return { ...actual, updateTodo: vi.fn() };
});

const DATA: InternDashboardApi = {
  hours: { completed: 120.5, target: 500, percent: 24.1, sources: { flobrain: 100.5, notion: 20 } },
  masterclasses_assigned: 3,
  tasks_this_week: { total: 4, sources: { flobrain: 3, notion: 1 } },
  tasks_in_progress: { total: 2, sources: { flobrain: 2, notion: 0 } },
  my_tasks: [
    { id: 1, source: "flobrain", title: "Build <script>", status: "in_progress", priority: "high", due_date: "2026-12-20", project: "FloBrain", team: "Frontend", url: null, blocked: false, created_at: null },
    { id: "notion:x", source: "notion", title: "Notion task", status: "todo", priority: null, due_date: null, project: null, url: "https://notion.so/x", blocked: true, created_at: null },
  ],
  deadlines: [{ title: "Ship onboarding", date: "2026-12-16", source: "flobrain", kind: "project", overdue: true }],
  blockers: [
    { id: "notion:x", source: "notion", title: "Notion task", status: "todo", priority: null, due_date: null, project: null, url: null, blocked: true, created_at: null },
  ],
  teams: [{ id: 6, name: "Frontend", my_role: "intern", lead: "Maria", member_count: 5 }],
  learning: {
    masterclasses_assigned: 3,
    masterclasses_not_started: 1,
    masterclasses_completed: 1,
    masterclasses_in_progress: 1,
    masterclasses_progress: 40,
    onboarding_status: null,
  },
  todos: [{ id: 9, title: "Read the handbook", completed: false }],
  my_time: { today_seconds: 3725, running: { id: 1, started_at: "2026-12-18T08:00:00Z", task: "Build" } },
  notion: { enabled: true, last_synced_at: null },
};

beforeEach(() => {
  vi.mocked(fetchInternDashboard).mockReset().mockResolvedValue(DATA);
  vi.mocked(updateTodo).mockReset().mockResolvedValue({
    id: 9,
    title: "Read the handbook",
    completed: true,
    created_at: "2026-12-18T09:00:00Z",
    updated_at: "2026-12-18T09:00:00Z",
  });
});

describe("InternDashboardScreen", () => {
  it("shows the caller's numbers with a subtle source breakdown", async () => {
    renderWithProviders(<InternDashboardScreen />);

    expect(await screen.findByText("120.5 / 500")).toBeInTheDocument();
    expect(screen.getByText("FloBrain 100.5h · Notion 20h")).toBeInTheDocument();
    expect(screen.getByText("FloBrain 3 · Notion 1")).toBeInTheDocument();
    expect(screen.getByText("01:02:05")).toBeInTheDocument();
    expect(screen.getByText('Timer running on "Build"')).toBeInTheDocument();
  });

  it("lists tasks, deadlines, blockers and team as plain text", async () => {
    renderWithProviders(<InternDashboardScreen />);

    const tasks = within(await screen.findByRole("region", { name: "My Tasks" }));
    expect(tasks.getByText("Build <script>")).toBeInTheDocument();
    expect(tasks.getByText("In Progress")).toBeInTheDocument();
    expect(tasks.getByText("Blocked")).toBeInTheDocument();
    expect(tasks.getByText("Notion")).toBeInTheDocument();

    expect(within(screen.getByRole("region", { name: "Upcoming Deadlines" })).getByText(/Overdue/)).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Blockers" })).getByText("Notion task")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "My Team" })).getByText("Frontend")).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Learning progress" })).toHaveAttribute("aria-valuenow", "40");
  });

  it("completes a to-do", async () => {
    renderWithProviders(<InternDashboardScreen />);

    fireEvent.click(await screen.findByRole("checkbox", { name: "Read the handbook" }));
    await waitFor(() => expect(updateTodo).toHaveBeenCalledWith(9, { completed: true }));
  });

  it("shows empty sections for a brand-new intern", async () => {
    vi.mocked(fetchInternDashboard).mockResolvedValue({
      ...DATA,
      my_tasks: [],
      deadlines: [],
      blockers: [],
      teams: [],
      todos: [],
      notion: { enabled: false, last_synced_at: null },
    });
    renderWithProviders(<InternDashboardScreen />);

    expect(await screen.findByText(/Welcome!/)).toBeInTheDocument();
    expect(screen.getByText("No open tasks assigned to you.")).toBeInTheDocument();
    expect(screen.getByText("No blockers to display.")).toBeInTheDocument();
    expect(screen.queryByText(/FloBrain \d/)).not.toBeInTheDocument();
  });

  it("shows an error with retry", async () => {
    vi.mocked(fetchInternDashboard).mockRejectedValue(new Error("Network down"));
    renderWithProviders(<InternDashboardScreen />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Network down");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
