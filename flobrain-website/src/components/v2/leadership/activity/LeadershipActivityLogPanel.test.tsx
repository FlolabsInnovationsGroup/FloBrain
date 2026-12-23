import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import LeadershipActivityLogPanel from "./LeadershipActivityLogPanel";
import {
  fetchActivity,
  fetchInternRows,
  type ActivityLogApi,
  type ActivityPageApi,
  type ActivityQuery,
} from "@/lib/api/leadership";
import { fetchProjects, fetchTeams } from "@/lib/v2-api";

vi.mock("@/lib/api/leadership", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/leadership")>();
  return { ...actual, fetchActivity: vi.fn(), fetchInternRows: vi.fn() };
});
vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return { ...actual, fetchTeams: vi.fn(), fetchProjects: vi.fn() };
});

function log(id: number, name: string): ActivityLogApi {
  return {
    id,
    date: "2026-12-15",
    user: { id: name === "Chilo" ? "u-chilo" : "u-other", name },
    role: "Intern",
    team: { id: 1, name: "Engineering" },
    project: { id: 3, name: "FloBrain" },
    activity_type: "time_logged",
    activity_label: "Time logged",
    details: `<b>Detail ${id}</b>`,
    target: null,
    start_time: null,
    end_time: null,
    start_clock: "09:00:00",
    end_clock: "10:30:00",
    minutes: 90,
    created_at: "2026-12-15T10:30:00Z",
  };
}

const ALL = Array.from({ length: 10 }, (_, i) => log(i + 1, i % 2 ? "Chilo" : "Diogo"));

/** Fake server: filters by user_id and pages like the backend. */
function fakeActivity(query: ActivityQuery = {}): Promise<ActivityPageApi> {
  const rows = query.user_id ? ALL.filter((r) => r.user.id === query.user_id) : ALL;
  const size = query.page_size ?? 25;
  const page = query.page ?? 1;
  const results = rows.slice((page - 1) * size, page * size);
  return Promise.resolve({
    results,
    summary: { total: rows.length, today: 3, active_users: 2 },
    pagination: {
      count: rows.length,
      page,
      page_size: size,
      total_pages: Math.ceil(rows.length / size),
      has_next: page * size < rows.length,
      has_previous: page > 1,
    },
  });
}

function dataRows() {
  const [, body] = screen.getAllByRole("rowgroup");
  return within(body)
    .getAllByRole("row")
    .filter((row) => row.getAttribute("aria-hidden") !== "true");
}

beforeEach(() => {
  vi.mocked(fetchActivity).mockReset().mockImplementation(fakeActivity);
  vi.mocked(fetchInternRows).mockResolvedValue([
    {
      id: "u-chilo",
      name: "Chilo",
      designation: "Intern",
      team: "Engineering",
      team_id: 1,
      project: "",
      project_id: null,
      hours: 0,
      specialization: "",
      open_tasks: 0,
      notion_hours_total: 0,
      row_key: "u-chilo:1",
      weekly_target_hours: 40,
      progress: 0,
      status: "Away",
    },
  ]);
  vi.mocked(fetchTeams).mockResolvedValue([]);
  vi.mocked(fetchProjects).mockResolvedValue([]);
});

describe("LeadershipActivityLogPanel", () => {
  it("renders API metrics, the column headers and the first page of 7", async () => {
    renderWithProviders(<LeadershipActivityLogPanel />);

    expect(await screen.findByText("Showing 1 to 7 of 10 activities")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Total Activities" })).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
    expect(screen.getByText("03")).toBeInTheDocument();
    for (const name of ["Date", "User", "Role", "Project", "Activity Details", "Time Logged", "Total"]) {
      expect(screen.getByRole("columnheader", { name })).toBeInTheDocument();
    }
    expect(dataRows()).toHaveLength(7);
    // API strings render as plain text.
    expect(screen.getByText("<b>Detail 1</b>")).toBeInTheDocument();
    expect(screen.getAllByText("09:00:00 - 10:30:00")[0]).toBeInTheDocument();
    expect(screen.getAllByText("90 Mins")[0]).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Prev/ })).toBeDisabled();
    expect(fetchActivity).toHaveBeenCalledWith(expect.objectContaining({ page: 1, page_size: 7 }));
  });

  it("pages through results on the server", async () => {
    renderWithProviders(<LeadershipActivityLogPanel />);
    await screen.findByText("Showing 1 to 7 of 10 activities");

    fireEvent.click(screen.getByRole("button", { name: /Next/ }));
    expect(await screen.findByText("Showing 8 to 10 of 10 activities")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Page 2" })).toHaveAttribute("aria-current", "page");
    expect(fetchActivity).toHaveBeenCalledWith(expect.objectContaining({ page: 2 }));
  });

  it("filters by intern via user_id and resets to the first page", async () => {
    renderWithProviders(<LeadershipActivityLogPanel />);
    await screen.findByText("Showing 1 to 7 of 10 activities");
    await screen.findByRole("option", { name: "Chilo" });

    fireEvent.click(screen.getByRole("button", { name: "Page 2" }));
    await screen.findByText("Showing 8 to 10 of 10 activities");
    fireEvent.change(screen.getByRole("combobox", { name: "Filter by intern" }), {
      target: { value: "u-chilo" },
    });

    expect(await screen.findByText("Showing 1 to 5 of 5 activities")).toBeInTheDocument();
    expect(fetchActivity).toHaveBeenLastCalledWith(
      expect.objectContaining({ user_id: "u-chilo", page: 1 })
    );
    for (const row of dataRows()) expect(row).toHaveTextContent("Chilo");
  });

  it("sends the date range as from/to", async () => {
    renderWithProviders(<LeadershipActivityLogPanel />);
    await screen.findByText("Showing 1 to 7 of 10 activities");

    fireEvent.change(screen.getByLabelText("From date"), { target: { value: "2026-12-01" } });
    fireEvent.change(screen.getByLabelText("To date"), { target: { value: "2026-12-15" } });

    await waitFor(() =>
      expect(fetchActivity).toHaveBeenLastCalledWith(
        expect.objectContaining({ from: "2026-12-01", to: "2026-12-15" })
      )
    );
  });

  it("shows an empty message when there is no activity", async () => {
    vi.mocked(fetchActivity).mockImplementation(() =>
      Promise.resolve({
        results: [],
        summary: { total: 0, today: 0, active_users: 0 },
        pagination: {
          count: 0,
          page: 1,
          page_size: 7,
          total_pages: 0,
          has_next: false,
          has_previous: false,
        },
      })
    );
    renderWithProviders(<LeadershipActivityLogPanel />);

    expect(await screen.findByText("No activity yet.")).toBeInTheDocument();
    expect(screen.getByText("Showing 0 activities")).toBeInTheDocument();
  });
});
