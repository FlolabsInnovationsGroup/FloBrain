import { screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/render";
import { fetchProfile, type ProfileApi } from "@/lib/api/settings";
import { fetchTeams } from "@/lib/api/teams";
import { fetchUserDirectory } from "@/lib/api/users";
import { LeadershipToolbar } from "@/components/v2/LeadershipToolbar";
import { TeamsOverview } from "./TeamsOverview";
import CreateTeamForm from "./CreateTeamForm";

vi.mock("@/lib/api/settings", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/settings")>();
  return { ...actual, fetchProfile: vi.fn() };
});
vi.mock("@/lib/api/teams", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/teams")>();
  return { ...actual, fetchTeams: vi.fn() };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: vi.fn() };
});

function profile(canCreate: boolean): ProfileApi {
  return {
    id: "u1",
    fullName: "Pat",
    email: "pat@example.com",
    designation: "",
    specialization: "",
    roles: canCreate ? ["team_lead"] : [],
    is_admin: false,
    is_team_lead: canCreate,
    lead_team_ids: [],
    can_create_teams: canCreate,
    email_verified: true,
  };
}

beforeEach(() => {
  vi.mocked(fetchTeams).mockResolvedValue([]);
  vi.mocked(fetchUserDirectory).mockResolvedValue({ results: [], count: 0, next: null, previous: null } as never);
});

describe("Create Team is offered only to users who may create teams", () => {
  it("hides the toolbar button for other users", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    renderWithProviders(<LeadershipToolbar pathname="/leadership/teams" />);
    await waitFor(() => expect(screen.queryByRole("link", { name: "Create Team" })).not.toBeInTheDocument());
    expect(screen.getByRole("link", { name: "Create Project" })).toBeInTheDocument();
  });

  it("shows the toolbar button for admins and approved team leads", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(true));
    renderWithProviders(<LeadershipToolbar pathname="/leadership/teams" />);
    expect(await screen.findByRole("link", { name: "Create Team" })).toBeInTheDocument();
  });

  it("hides the empty-state create link for other users", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    renderWithProviders(<TeamsOverview />);
    expect(await screen.findByText("No teams yet")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("link", { name: "Create a team" })).not.toBeInTheDocument());
  });

  it("explains instead of showing the form to other users", async () => {
    vi.mocked(fetchProfile).mockResolvedValue(profile(false));
    renderWithProviders(<CreateTeamForm />);
    expect(await screen.findByText(/Only admins and team leads approved by an admin/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /create team/i })).not.toBeInTheDocument();
  });
});
