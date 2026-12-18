import { screen } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { fetchTeams, type TeamApi } from "@/lib/api/teams";
import { renderWithProviders } from "@/test/render";
import { TeamsOverview } from "./TeamsOverview";

vi.mock("@/lib/api/teams", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/teams")>();
  return { ...actual, fetchTeams: vi.fn() };
});

const team: TeamApi = {
  id: 3,
  name: "Design",
  description: "UX research",
  lead: "Amara",
  member_count: 2,
  progress: 50,
  completed_tasks: 1,
  total_tasks: 2,
  created_at: "",
};

function forbidden() {
  const headers = new AxiosHeaders();
  return new AxiosError("Forbidden", "ERR_BAD_REQUEST", { headers }, null, {
    status: 403,
    statusText: "",
    data: {},
    headers,
    config: { headers },
  });
}

beforeEach(() => {
  vi.mocked(fetchTeams).mockReset();
});

describe("TeamsOverview", () => {
  it("renders the teams from the API", async () => {
    vi.mocked(fetchTeams).mockResolvedValue([team]);
    renderWithProviders(<TeamsOverview />);

    expect(await screen.findByRole("heading", { name: "Design" })).toBeInTheDocument();
    expect(screen.getByText("Lead: Amara")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Design/ })).toHaveAttribute("href", "/leadership/teams/3");
  });

  it("shows an empty state with a create link, not sample data", async () => {
    vi.mocked(fetchTeams).mockResolvedValue([]);
    renderWithProviders(<TeamsOverview />);

    expect(await screen.findByText("No teams yet")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create a team" })).toHaveAttribute(
      "href",
      "/leadership/teams/new"
    );
  });

  it("shows load errors", async () => {
    vi.mocked(fetchTeams).mockRejectedValue(new Error("Network down"));
    renderWithProviders(<TeamsOverview />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Network down");
  });

  it("shows the no-permission state on 403", async () => {
    vi.mocked(fetchTeams).mockImplementation(() => Promise.reject(forbidden()));
    renderWithProviders(<TeamsOverview />);
    expect(await screen.findByText("No Permission")).toBeInTheDocument();
  });
});
