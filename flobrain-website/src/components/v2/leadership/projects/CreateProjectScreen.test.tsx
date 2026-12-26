import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { useRouter } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createProject, type ProjectDetailApi } from "@/lib/api/projects";
import { fetchTeams } from "@/lib/api/teams";
import { fetchUserDirectory } from "@/lib/api/users";
import { renderWithProviders } from "@/test/render";
import { CreateProjectScreen, describeCreateProjectError } from "./CreateProjectScreen";

vi.mock("@/lib/api/teams", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/teams")>();
  return { ...actual, fetchTeams: vi.fn() };
});
vi.mock("@/lib/api/projects", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/projects")>();
  return { ...actual, createProject: vi.fn() };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: vi.fn() };
});

const push = vi.fn();
const back = vi.fn();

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

function person(id: string, name: string) {
  return {
    id,
    name,
    handle: id,
    initials: "",
    online: false,
    email: "",
    designation: "",
    specialization: "",
    notion_role: "",
    teams: [],
  };
}

beforeEach(() => {
  vi.mocked(useRouter).mockReturnValue({
    push,
    back,
    replace: vi.fn(),
    prefetch: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    bfcacheId: "test",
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
  vi.mocked(fetchUserDirectory).mockResolvedValue({
    results: [person("u-1", "Amara Okafor"), person("u-2", "Ben Lewis")],
    pagination: { count: 2, page: 1, page_size: 50, total_pages: 1, has_next: false, has_previous: false },
  });
  vi.mocked(createProject).mockReset();
});

async function fillAndSubmit() {
  await screen.findByRole("option", { name: "Design Team" }, { timeout: 5000 });
  fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "Flohealth" } });
  fireEvent.change(screen.getByLabelText("Team"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Create Project" }));
}

describe("CreateProjectScreen", () => {
  it("loads the chosen team's people for the manager dropdown", async () => {
    renderWithProviders(<CreateProjectScreen />);

    await screen.findByRole("option", { name: "Design Team" }, { timeout: 5000 });
    expect(fetchUserDirectory).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Team"), { target: { value: "1" } });

    const manager = screen.getByLabelText("Project manager");
    await waitFor(() => expect(manager.querySelectorAll('option[value="u-1"]')).toHaveLength(1));
    expect(fetchUserDirectory).toHaveBeenCalledWith(expect.objectContaining({ team_id: 1 }));
  });

  it("creates the project and opens it", async () => {
    vi.mocked(createProject).mockResolvedValue({ id: 9 } as ProjectDetailApi);
    renderWithProviders(<CreateProjectScreen />);
    await fillAndSubmit();

    await waitFor(() => expect(push).toHaveBeenCalledWith("/leadership/projects/9"));
    expect(vi.mocked(createProject).mock.calls[0][0]).toEqual({
      name: "Flohealth",
      team_id: 1,
      team_lead_id: null,
      status: "on_track",
      target_date: null,
      description: "",
      priority: "high",
      member_ids: [],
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
