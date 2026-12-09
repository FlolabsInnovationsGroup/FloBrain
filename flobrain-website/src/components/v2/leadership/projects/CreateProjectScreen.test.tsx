import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { useRouter } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createProject, fetchInterns, fetchTeams, type ProjectApi } from "@/lib/v2-api";
import { renderWithProviders } from "@/test/render";
import { CreateProjectScreen, describeCreateProjectError } from "./CreateProjectScreen";

vi.mock("@/lib/v2-api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/v2-api")>();
  return {
    ...actual,
    fetchTeams: vi.fn(),
    fetchInterns: vi.fn(),
    createProject: vi.fn(),
  };
});

const push = vi.fn();
const back = vi.fn();

const created: ProjectApi = {
  id: 9,
  name: "Flohealth",
  team: "Design Team",
  team_lead: "amara",
  interns: 0,
  progress: 0,
  status: "On Track",
  target_date: null,
};

function axiosError(status: number, data: unknown) {
  const headers = new AxiosHeaders();
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", { headers }, null, {
    status,
    statusText: "",
    data,
    headers,
    config: { headers },
  });
}

beforeEach(() => {
  vi.mocked(useRouter).mockReturnValue({
    push,
    back,
    replace: vi.fn(),
    prefetch: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
  });
  push.mockReset();
  vi.mocked(fetchTeams).mockResolvedValue([
    {
      id: 1,
      name: "Design Team",
      description: "",
      lead: "",
      member_count: 3,
      progress: 0,
      completed_tasks: 0,
      total_tasks: 0,
      created_at: "",
    },
  ]);
  // The same person in two teams is listed once.
  const intern = { designation: "Intern", project: "", hours: 0, specialization: "" };
  vi.mocked(fetchInterns).mockResolvedValue([
    { ...intern, id: "u-1", name: "Amara Okafor", team: "Design Team" },
    { ...intern, id: "u-1", name: "Amara Okafor", team: "Space Team" },
    { ...intern, id: "u-2", name: "Ben Lewis", team: "Design Team" },
  ]);
  vi.mocked(createProject).mockReset();
});

async function fillAndSubmit() {
  await screen.findByRole("option", { name: "Design Team" });
  fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "Flohealth" } });
  fireEvent.change(screen.getByLabelText("Team"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Create Project" }));
}

describe("CreateProjectScreen", () => {
  it("loads teams and de-duplicated people into the dropdowns", async () => {
    renderWithProviders(<CreateProjectScreen />);

    expect(await screen.findByRole("option", { name: "Design Team" })).toBeInTheDocument();
    const manager = screen.getByLabelText("Project manager");
    await waitFor(() => expect(manager.querySelectorAll('option[value="u-1"]')).toHaveLength(1));
  });

  it("creates the project and returns to the project list", async () => {
    vi.mocked(createProject).mockResolvedValue(created);
    renderWithProviders(<CreateProjectScreen />);
    await fillAndSubmit();

    await waitFor(() => expect(push).toHaveBeenCalledWith("/leadership/projects"));
    expect(vi.mocked(createProject).mock.calls[0][0]).toEqual({
      name: "Flohealth",
      team_id: 1,
      team_lead_id: null,
      status: "on_track",
      target_date: null,
    });
  });

  it("shows the server's reason when saving fails", async () => {
    vi.mocked(createProject).mockRejectedValue(
      axiosError(403, { detail: "Only team leads can create projects." }),
    );
    renderWithProviders(<CreateProjectScreen />);
    await fillAndSubmit();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Only team leads can create projects.",
    );
    expect(push).not.toHaveBeenCalled();
  });

  it("warns when the dropdown data can't be loaded", async () => {
    vi.mocked(fetchTeams).mockRejectedValue(new Error("network"));
    renderWithProviders(<CreateProjectScreen />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Teams or members couldn't be loaded",
    );
  });
});

describe("describeCreateProjectError", () => {
  it("reads detail, field errors, auth and network failures", () => {
    expect(describeCreateProjectError(axiosError(400, { name: ["This field is required."] }))).toBe(
      "This field is required.",
    );
    expect(describeCreateProjectError(axiosError(401, {}))).toBe("Sign in to create a project.");
    expect(describeCreateProjectError(new AxiosError("Network Error"))).toMatch(/reach the server/);
    expect(describeCreateProjectError(new Error("boom"))).toMatch(/Couldn't create the project/);
  });
});
