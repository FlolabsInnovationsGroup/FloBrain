import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  addTeamMember,
  fetchMyUserId,
  fetchTeam,
  removeTeamMember,
  type TeamDetailApi,
} from "@/lib/api/teams";
import { fetchUserDirectory } from "@/lib/api/users";
import { renderWithProviders } from "@/test/render";
import { TeamDetailClient } from "./TeamDetailClient";

vi.mock("@/lib/api/teams", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/teams")>();
  return {
    ...actual,
    fetchTeam: vi.fn(),
    fetchMyUserId: vi.fn(),
    addTeamMember: vi.fn(),
    removeTeamMember: vi.fn(),
  };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: vi.fn() };
});

const team: TeamDetailApi = {
  id: 3,
  name: "Design",
  description: "UX",
  department: "Product",
  lead: "Lead Person",
  created_by: { id: "lead", name: "Lead Person" },
  members: [
    { id: 1, user_id: "lead", user_name: "Lead Person", role: "lead", joined_at: "" },
    { id: 2, user_id: "ben", user_name: "Ben Lewis", role: "member", joined_at: "" },
  ],
  member_count: 2,
  progress: 0,
  completed_tasks: 0,
  total_tasks: 0,
  blockers: 0,
  active_interns: 0,
  active_projects: 1,
  projects: [{ id: 9, name: "FloHealth", active_tasks: 1, closed_tasks: 0, active_interns: 0, progress: 20 }],
  status: "on_track",
  status_label: "On track",
  created_at: "",
  updated_at: "",
};

function directoryUser(id: string, name: string) {
  return {
    id,
    name,
    handle: id,
    initials: name.slice(0, 2),
    online: false,
    email: `${id}@example.com`,
    designation: "",
    specialization: "",
    notion_role: "",
    teams: [],
  };
}

beforeEach(() => {
  vi.mocked(fetchTeam).mockResolvedValue(team);
  vi.mocked(fetchMyUserId).mockResolvedValue("lead");
  vi.mocked(fetchUserDirectory).mockResolvedValue({
    results: [directoryUser("ben", "Ben Lewis"), directoryUser("cara", "Cara Diaz")],
    pagination: { count: 2, page: 1, page_size: 50, total_pages: 1, has_next: false, has_previous: false },
  });
  vi.mocked(addTeamMember).mockReset();
  vi.mocked(removeTeamMember).mockReset();
});

describe("TeamDetailClient", () => {
  it("shows the team, its project and members", async () => {
    renderWithProviders(<TeamDetailClient id="3" />);
    expect(await screen.findByText("DESIGN TEAM")).toBeInTheDocument();
    expect(screen.getByText("Department: Product")).toBeInTheDocument();
    expect(screen.getByText("PROJECT: FloHealth")).toBeInTheDocument();
    expect(screen.getByText("MEMBERS (2)")).toBeInTheDocument();
  });

  it("lets a lead remove a member after confirming, but not themselves", async () => {
    vi.mocked(removeTeamMember).mockResolvedValue();
    renderWithProviders(<TeamDetailClient id="3" />);
    const remove = await screen.findByRole("button", { name: "Remove Ben Lewis" });
    expect(screen.queryByRole("button", { name: "Remove Lead Person" })).not.toBeInTheDocument();

    fireEvent.click(remove);
    expect(removeTeamMember).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(removeTeamMember).toHaveBeenCalledWith("3", "ben"));
  });

  it("adds a person found in the directory, excluding current members", async () => {
    vi.mocked(addTeamMember).mockResolvedValue({
      ...team,
      members: [...team.members, { id: 3, user_id: "cara", user_name: "Cara Diaz", role: "intern", joined_at: "" }],
    });
    renderWithProviders(<TeamDetailClient id="3" />);
    const form = await screen.findByRole("form", { name: "Add a team member" });
    const person = within(form).getByLabelText("Person");
    await waitFor(() => expect(within(person).getByRole("option", { name: "Cara Diaz" })).toBeInTheDocument());
    expect(within(person).queryByRole("option", { name: "Ben Lewis" })).not.toBeInTheDocument();

    fireEvent.change(person, { target: { value: "cara" } });
    fireEvent.change(within(form).getByLabelText("Role"), { target: { value: "intern" } });
    fireEvent.click(within(form).getByRole("button", { name: "Add member" }));

    await waitFor(() => expect(addTeamMember).toHaveBeenCalledWith("3", { user_id: "cara", role: "intern" }));
    expect(await screen.findByText("MEMBERS (3)")).toBeInTheDocument();
  });

  it("hides member controls from non-leads", async () => {
    vi.mocked(fetchMyUserId).mockResolvedValue("ben");
    renderWithProviders(<TeamDetailClient id="3" />);
    await screen.findByText("MEMBERS (2)");
    expect(screen.queryByRole("form", { name: "Add a team member" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Remove/ })).not.toBeInTheDocument();
  });
});
