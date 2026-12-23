import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { usePathname } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LeadershipDashboardPage from "@/app/(v2)/leadership/dashboard/page";
import LeadershipPreview from "@/app/leadership-preview/page";
import { renderWithProviders } from "@/test/render";
import { PageStructure } from "./PageStructure";
import { fetchLeadershipSummary, type LeadershipSummaryApi } from "@/lib/api/leadership";

vi.mock("@/lib/api/leadership", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/leadership")>();
  return { ...actual, fetchLeadershipSummary: vi.fn() };
});

function count(total: number, notion = 0) {
  return { total, sources: { flobrain: total - notion, notion } };
}

const SUMMARY: LeadershipSummaryApi = {
  teams: [
    { id: 1, name: "Frontend", lead: "Maria", members: 6, progress: 75, status: "on_track", status_label: "On track" },
    { id: 2, name: "Backend", lead: "Ofon", members: 8, progress: 60, status: "at_risk", status_label: "At risk" },
    { id: 3, name: "Design", lead: "Ceren", members: 4, progress: 90, status: "on_track", status_label: "On track" },
  ],
  interns: [
    { id: "a", name: "Demo Intern A", team: "Frontend", team_id: 1, tasks: 4, hours: 28, progress: 70, status: "Active" },
    { id: "b", name: "Demo Intern B", team: "Backend", team_id: 2, tasks: 3, hours: 18, progress: 45, status: "Away" },
    { id: "c", name: "Demo Intern C", team: "Design", team_id: 3, tasks: 5, hours: 36, progress: 90, status: "Active" },
  ],
  scope: {
    teams: [
      { id: 1, name: "Frontend", notion_linked: true },
      { id: 2, name: "Backend", notion_linked: false },
      { id: 3, name: "Design", notion_linked: false },
    ],
    week: { start_date: "2026-12-14", end_date: "2026-12-20", timezone: "UTC", week_start_day: "monday" },
  },
  total_interns: count(24, 4),
  active_projects: 8,
  tasks_completed_this_week: count(37, 7),
  pending_tasks: count(12),
  project_blockers: count(3),
  new_tasks: [],
  milestones: [
    { id: 1, project_name: "FloBrain V2 Dashboard", milestone: "Beta", type: "Milestone", team: "Frontend", target_date: "2026-10-28", status: "on_track", overdue: false },
    { id: 2, project_name: "User Authentication", type: "Deadline", team: "Backend", target_date: "2026-11-02", status: "at_risk", overdue: false },
    { id: "milestone-3", project_name: "UI Design Review", type: "Milestone", team: "Design", target_date: "2026-11-05", status: "on_track", overdue: false },
  ],
  notion: { enabled: true, last_synced_at: null },
};

const scrollIntoView = vi.fn();

async function renderRoute() {
  const result = renderWithProviders(
    <PageStructure>
      <LeadershipDashboardPage />
    </PageStructure>,
  );
  await screen.findByRole("table", { name: "TEAM OVERVIEW" });
  return result;
}

function searchFor(value: string) {
  fireEvent.change(screen.getByRole("searchbox"), { target: { value } });
}

function table(name: string) {
  return screen.queryByRole("table", { name });
}

function section(title: string) {
  return within(screen.getByRole("heading", { level: 2, name: title }).closest("section")!);
}

beforeEach(() => {
  vi.mocked(fetchLeadershipSummary).mockReset().mockResolvedValue(SUMMARY);
  scrollIntoView.mockClear();
  HTMLElement.prototype.scrollIntoView = scrollIntoView;
  vi.mocked(usePathname).mockReturnValue("/leadership/dashboard");
});

describe("Leadership Dashboard in the V2 shell", () => {
  it("renders the KPI cards, tables, progress bars and status badges", async () => {
    await renderRoute();

    for (const [label, value] of [
      ["Total Interns", "24"],
      ["Active Projects", "8"],
      ["Tasks Completed This Week", "37"],
      ["Pending Tasks", "12"],
      ["Project Blockers", "3"],
    ]) {
      expect(within(screen.getByText(label).closest("article")!).getByText(value)).toBeInTheDocument();
    }
    expect(screen.getAllByRole("table")).toHaveLength(3);
    expect(table("TEAM OVERVIEW")).toHaveTextContent("Frontend");
    expect(table("INTERN OVERVIEW")).toHaveTextContent("Demo Intern A");
    expect(table("DEADLINES / MILESTONES")).toHaveTextContent("User Authentication");
    expect(screen.getAllByRole("progressbar")).toHaveLength(6);
    expect(screen.getByText("At risk")).toBeInTheDocument();
    expect(screen.getByText("Away")).toBeInTheDocument();
  });

  it("adapts to the shell without nesting its containers or the V1 navbar", async () => {
    await renderRoute();

    expect(document.querySelectorAll("main")).toHaveLength(0);
    expect(document.querySelectorAll(".fb-v2-content")).toHaveLength(1);
    expect(document.querySelector(".fb-v2-content .fb-v2-dashboard")).toBeInTheDocument();
    expect(document.querySelector(".fb-v2-preview")).not.toBeInTheDocument();
    expect(document.querySelector(".fb-v2-lead-panel")).not.toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    // Only the V2 top bar, never the V1 navbar.
    expect(screen.getAllByRole("banner")).toHaveLength(1);
    expect(screen.getByRole("banner")).toHaveClass("fb-v2-topbar");
  });

  it("uses only the shared create links and search", async () => {
    await renderRoute();

    for (const [name, href] of [
      ["Create Team", "/leadership/teams/new"],
      ["Create Project", "/leadership/projects/new"],
      ["Create Task", "/leadership/tasks/new"],
    ]) {
      expect(screen.getAllByRole("link", { name })).toHaveLength(1);
      expect(screen.getByRole("link", { name })).toHaveAttribute("href", href);
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
    }
    expect(screen.getAllByRole("searchbox")).toHaveLength(1);
    expect(document.querySelector("dialog")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Jump to search result" })).not.toBeInTheDocument();
  });

  it("does not show the demo banner", async () => {
    await renderRoute();

    expect(screen.queryByText(/demo mode/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/mock data/i)).not.toBeInTheDocument();
  });

  it("links each section's VIEW ALL to its full page", async () => {
    await renderRoute();

    for (const [title, name, href] of [
      ["TEAM OVERVIEW", "View all teams", "/leadership/teams"],
      ["INTERN OVERVIEW", "View all interns", "/leadership/interns"],
      ["DEADLINES / MILESTONES", "View all projects", "/leadership/projects"],
    ]) {
      const link = section(title).getByRole("link", { name });
      expect(link).toHaveTextContent("VIEW ALL");
      expect(link).toHaveAttribute("href", href);
    }
  });

  it("keeps Leadership and Dashboard selected in the shared navigation", async () => {
    await renderRoute();

    expect(screen.getByRole("link", { name: "LEAD CONTROLS" })).toHaveAttribute("aria-current", "page");
    const tabs = within(screen.getByRole("navigation", { name: "Leadership" }));
    for (const link of tabs.getAllByRole("link")) expect(link).not.toHaveAttribute("aria-current");
  });

  it("filters teams, interns and milestones from the shared search", async () => {
    await renderRoute();

    searchFor("AT RISK");
    expect(table("TEAM OVERVIEW")).toHaveTextContent("Backend");
    expect(table("TEAM OVERVIEW")).not.toHaveTextContent("Frontend");
    expect(table("INTERN OVERVIEW")).not.toBeInTheDocument();
    expect(table("DEADLINES / MILESTONES")).not.toBeInTheDocument();

    searchFor("Demo Intern B");
    expect(table("TEAM OVERVIEW")).not.toBeInTheDocument();
    expect(table("INTERN OVERVIEW")).toHaveTextContent("Demo Intern B");
    expect(table("INTERN OVERVIEW")).not.toHaveTextContent("Demo Intern A");
    expect(table("DEADLINES / MILESTONES")).not.toBeInTheDocument();

    searchFor("User Authentication");
    expect(table("TEAM OVERVIEW")).not.toBeInTheDocument();
    expect(table("INTERN OVERVIEW")).not.toBeInTheDocument();
    expect(table("DEADLINES / MILESTONES")).toHaveTextContent("User Authentication");

    searchFor("no-such-result");
    expect(screen.getByRole("status")).toHaveTextContent('No matches found for "no-such-result"');

    searchFor("");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getAllByRole("table")).toHaveLength(3);
  });

  it("clears on Escape and jumps to the first result on Enter", async () => {
    await renderRoute();
    const search = screen.getByRole("searchbox");

    fireEvent.keyDown(search, { key: "Enter" });
    expect(scrollIntoView).not.toHaveBeenCalled();

    searchFor("Demo Intern B");
    fireEvent.keyDown(search, { key: "Enter" });
    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    expect(scrollIntoView).toHaveBeenCalledWith({ behavior: "smooth", block: "start" });

    fireEvent.keyDown(search, { key: "Escape" });
    expect(search).toHaveValue("");
    expect(screen.getAllByRole("table")).toHaveLength(3);
  });
});

describe("Leadership Dashboard data", () => {
  it("shows the FloBrain / Notion breakdown subtly under mixed numbers", async () => {
    await renderRoute();

    const interns = within(screen.getByText("Total Interns").closest("article")!);
    expect(interns.getByText("FloBrain 20 · Notion 4")).toBeInTheDocument();
    expect(table("DEADLINES / MILESTONES")).toHaveTextContent("FloBrain V2 Dashboard — Beta");
    expect(table("DEADLINES / MILESTONES")).toHaveTextContent("Nov 2, 2026");
  });

  it("filters by team through ?team_id=", async () => {
    await renderRoute();

    fireEvent.change(screen.getByRole("combobox", { name: "Team" }), { target: { value: "2" } });
    await waitFor(() => expect(fetchLeadershipSummary).toHaveBeenCalledWith(2));
  });

  it("shows new tasks with their source and status", async () => {
    vi.mocked(fetchLeadershipSummary).mockResolvedValue({
      ...SUMMARY,
      new_tasks: [
        { id: "notion:abc", source: "notion", title: "Write <b>docs</b>", status: "in_progress", priority: null, due_date: null, project: null, team: "Frontend", url: null, blocked: false, created_at: "2026-12-15T09:00:00Z" },
        { id: 7, source: "flobrain", title: "Fix login", status: "todo", priority: "high", due_date: null, project: "Auth", team: "Backend", url: null, blocked: true, created_at: "2026-12-14T09:00:00Z" },
      ],
    });
    await renderRoute();

    const tasks = section("NEW TASKS");
    expect(tasks.getByText("Write <b>docs</b>")).toBeInTheDocument();
    expect(tasks.getByText("Notion")).toBeInTheDocument();
    expect(tasks.getByText("In progress")).toBeInTheDocument();
    expect(tasks.getByText("Blocked")).toBeInTheDocument();
  });

  it("shows a no-permission state for users who lead no team", async () => {
    vi.mocked(fetchLeadershipSummary).mockRejectedValue(
      new AxiosError("Forbidden", "ERR", undefined, undefined, {
        status: 403,
        statusText: "",
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: "The leadership dashboard is only available to team leads." },
      }),
    );
    renderWithProviders(
      <PageStructure>
        <LeadershipDashboardPage />
      </PageStructure>,
    );

    expect(await screen.findByText("Team leads only")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});

describe("Shared search on other V2 routes", () => {
  it("stays typable on Teams and Interns with nothing to jump to", () => {
    for (const path of ["/leadership/teams", "/leadership/interns"]) {
      vi.mocked(usePathname).mockReturnValue(path);
      const { unmount } = renderWithProviders(<PageStructure />);
      const search = screen.getByRole("searchbox");

      searchFor("Frontend");
      expect(search).toHaveValue("Frontend");
      fireEvent.keyDown(search, { key: "Enter" });
      expect(scrollIntoView).not.toHaveBeenCalled();
      fireEvent.keyDown(search, { key: "Escape" });
      expect(search).toHaveValue("");
      unmount();
    }
  });

  it("clears the query when the route changes", () => {
    const { rerender } = renderWithProviders(<PageStructure />);
    searchFor("Frontend");

    vi.mocked(usePathname).mockReturnValue("/leadership/teams");
    rerender(<PageStructure />);

    expect(screen.getByRole("searchbox")).toHaveValue("");
  });

  it("stays hidden on routes without search", () => {
    vi.mocked(usePathname).mockReturnValue("/leadership/projects");
    renderWithProviders(<PageStructure />);

    expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
  });
});

describe("Leadership preview compatibility", () => {
  it("keeps its own page, controls and dialog outside the shell", () => {
    vi.mocked(usePathname).mockReturnValue("/leadership-preview");
    render(<LeadershipPreview />);

    expect(document.querySelectorAll(".fb-v2-preview main.fb-v2-content")).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "Leadership Dashboard" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Team" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Jump to search result" })).toBeInTheDocument();
    expect(document.querySelectorAll("dialog")).toHaveLength(1);
    expect(screen.getAllByRole("table")).toHaveLength(3);
  });

  it("keeps its demo notice and has no VIEW ALL links", () => {
    vi.mocked(usePathname).mockReturnValue("/leadership-preview");
    render(<LeadershipPreview />);

    expect(screen.getByText(/demo mode: changes use mock data/i)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /view all/i })).not.toBeInTheDocument();
  });
});
