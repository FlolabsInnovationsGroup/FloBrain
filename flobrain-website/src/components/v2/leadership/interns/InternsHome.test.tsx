import { fireEvent, screen, within } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, it, expect, vi } from "vitest";
import { renderWithProviders } from "@/test/render";
import { InternsHome } from "./InternsHome";
import { fetchInternRows, type InternRowApi } from "@/lib/api/leadership";

vi.mock("@/lib/api/leadership", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/leadership")>();
  return { ...actual, fetchInternRows: vi.fn() };
});

function row(id: string, name: string, team: string, teamId: number): InternRowApi {
  return {
    id,
    name,
    designation: `${name} designation`,
    team,
    team_id: teamId,
    project: "FloBrain Portal",
    project_id: 1,
    hours: 12,
    specialization: `${name} specialization`,
    open_tasks: 2,
    notion_hours_total: 0,
    row_key: `${id}:${teamId}`,
    weekly_target_hours: 40,
    progress: 30,
    status: "Active",
  };
}

const ROWS: InternRowApi[] = [
  row("u1", "Claudia Lopez", "Design", 1),
  row("u2", "Maya Patel", "Team 2", 2),
  row("u3", "Daniel Kim", "Team 2", 2),
  // Same intern in two teams: two rows, same id, distinct row_key.
  row("u2", "Maya Patel", "Design", 1),
];

beforeEach(() => {
  vi.mocked(fetchInternRows).mockReset();
});

describe("InternsHome", () => {
  it("renders one card per intern row from the API", async () => {
    vi.mocked(fetchInternRows).mockResolvedValue(ROWS);
    renderWithProviders(<InternsHome />);

    expect(await screen.findByRole("heading", { name: "Claudia Lopez" })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { name: "Maya Patel" })).toHaveLength(2);
    expect(screen.getByText("Daniel Kim specialization")).toBeInTheDocument();
    expect(screen.getByText("4 interns")).toBeInTheDocument();
  });

  it("counts interns per team and filters when a team box is clicked", async () => {
    vi.mocked(fetchInternRows).mockResolvedValue(ROWS);
    renderWithProviders(<InternsHome />);

    const summary = await screen.findByRole("list", { name: "Interns per team" });
    const teamTwo = within(summary).getByRole("button", { name: /Team 2/ });
    expect(teamTwo).toHaveTextContent("2");

    fireEvent.click(teamTwo);
    expect(teamTwo).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("2 interns")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Claudia Lopez" })).not.toBeInTheDocument();

    fireEvent.click(within(summary).getByRole("button", { name: /All/ }));
    expect(screen.getByText("4 interns")).toBeInTheDocument();
  });

  it("shows an empty state instead of sample data when there are no interns", async () => {
    vi.mocked(fetchInternRows).mockResolvedValue([]);
    renderWithProviders(<InternsHome />);

    expect(await screen.findByText(/No interns yet/)).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Interns per team" })).not.toBeInTheDocument();
  });

  it("shows the error with a retry button", async () => {
    vi.mocked(fetchInternRows).mockRejectedValue(
      new AxiosError("boom", "ERR", undefined, undefined, {
        status: 500,
        statusText: "",
        headers: {},
        config: { headers: new AxiosHeaders() },
        data: { detail: "Server exploded." },
      })
    );
    renderWithProviders(<InternsHome />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Server exploded.");
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});
