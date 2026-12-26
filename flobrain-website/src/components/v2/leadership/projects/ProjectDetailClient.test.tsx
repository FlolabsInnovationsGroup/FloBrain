import { fireEvent, screen, waitFor } from "@testing-library/react";
import { AxiosError, AxiosHeaders } from "axios";
import { useRouter } from "next/navigation";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  deleteProject,
  fetchProject,
  updateGoal,
  updateProject,
  type ProjectDetailApi,
} from "@/lib/api/projects";
import { fetchUserDirectory } from "@/lib/api/users";
import { renderWithProviders } from "@/test/render";
import { applyChange, ProjectDetailClient } from "./ProjectDetailClient";

vi.mock("@/lib/api/projects", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/projects")>();
  return {
    ...actual,
    fetchProject: vi.fn(),
    updateGoal: vi.fn(),
    updateProject: vi.fn(),
    deleteProject: vi.fn(),
  };
});
vi.mock("@/lib/api/users", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/users")>();
  return { ...actual, fetchUserDirectory: vi.fn() };
});

const push = vi.fn();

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

const project: ProjectDetailApi = {
  id: 1,
  name: "FloHealth",
  team: "Design",
  team_id: 3,
  team_lead: "Amara",
  team_lead_id: "u-1",
  interns: 0,
  progress: 40,
  status: "on_track",
  status_label: "On Track",
  priority: "high",
  target_date: "2027-03-01",
  description: "Companion app",
  project_type: "MVP",
  tasks: 0,
  open_tasks: 0,
  done_tasks: 0,
  members: [],
  goals: [{ id: 7, label: "Scope", done: false }],
  milestones: [{ id: 8, label: "Beta", progress: 40, target_date: "2027-01-10" }],
  timeline: [{ id: 8, label: "Beta", date: "2027-01-10", state: "current" }],
  created_by: null,
  created_at: "",
  updated_at: "",
  can_edit: true,
  can_delete: true,
};

beforeEach(() => {
  vi.mocked(useRouter).mockReturnValue({
    push,
    back: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    forward: vi.fn(),
    refresh: vi.fn(),
    bfcacheId: "test",
  });
  push.mockReset();
  vi.mocked(fetchProject).mockReset();
  vi.mocked(fetchProject).mockResolvedValue(project);
  vi.mocked(updateGoal).mockReset();
  vi.mocked(updateProject).mockReset();
  vi.mocked(deleteProject).mockReset();
  vi.mocked(fetchUserDirectory).mockResolvedValue({
    results: [],
    pagination: { count: 0, page: 1, page_size: 50, total_pages: 0, has_next: false, has_previous: false },
  });
});

describe("ProjectDetailClient", () => {
  it("loads the project detail", async () => {
    renderWithProviders(<ProjectDetailClient projectId="1" />);
    expect(await screen.findByRole("heading", { name: "FloHealth" })).toBeInTheDocument();
    expect(fetchProject).toHaveBeenCalledWith("1");
    expect(screen.getByText("Companion app")).toBeInTheDocument();
  });

  it("shows not found and no-permission states", async () => {
    vi.mocked(fetchProject).mockRejectedValue(axiosError(404, { detail: "No Project matches the given query." }));
    const { unmount } = renderWithProviders(<ProjectDetailClient projectId="99" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Project not found.");
    unmount();

    vi.mocked(fetchProject).mockRejectedValue(axiosError(403, {}));
    renderWithProviders(<ProjectDetailClient projectId="99" />);
    expect(await screen.findByText("No Permission")).toBeInTheDocument();
  });

  it("toggles a goal optimistically and rolls back on error", async () => {
    let reject: (error: unknown) => void = () => {};
    vi.mocked(updateGoal).mockImplementation(
      () => new Promise((_resolve, rejectFn) => (reject = rejectFn))
    );
    renderWithProviders(<ProjectDetailClient projectId="1" />);
    const goal = await screen.findByLabelText("Scope");
    expect(goal).not.toBeChecked();

    fireEvent.click(goal);
    await waitFor(() => expect(screen.getByLabelText("Scope")).toBeChecked());
    expect(updateGoal).toHaveBeenCalledWith("1", 7, { done: true });

    reject(axiosError(403, { detail: "Only team leads or the project lead can change this project." }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only team leads");
    await waitFor(() => expect(screen.getByLabelText("Scope")).not.toBeChecked());
  });

  it("edits the project fields", async () => {
    vi.mocked(updateProject).mockResolvedValue({ ...project, name: "FloHealth 2" });
    renderWithProviders(<ProjectDetailClient projectId="1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit Project" }));
    fireEvent.change(screen.getByLabelText("Project name"), { target: { value: "  FloHealth 2 " } });
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "at_risk" } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() =>
      expect(updateProject).toHaveBeenCalledWith(
        "1",
        expect.objectContaining({ name: "FloHealth 2", status: "at_risk", team_lead_id: "u-1" })
      )
    );
    expect(await screen.findByRole("heading", { name: "FloHealth 2" })).toBeInTheDocument();
  });

  it("deletes the project after confirming and returns to the list", async () => {
    vi.mocked(deleteProject).mockResolvedValue();
    renderWithProviders(<ProjectDetailClient projectId="1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Delete Project" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete project" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/leadership/projects"));
    expect(deleteProject).toHaveBeenCalledWith("1");
  });

  it("hides editing for read-only viewers", async () => {
    vi.mocked(fetchProject).mockResolvedValue({ ...project, can_edit: false });
    renderWithProviders(<ProjectDetailClient projectId="1" />);
    await screen.findByRole("heading", { name: "FloHealth" });
    expect(screen.queryByRole("button", { name: "Edit Project" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Scope")).toBeDisabled();
  });
});

describe("applyChange", () => {
  it("applies optimistic goal and milestone changes", () => {
    expect(applyChange(project, { kind: "addGoal", label: "New", tempId: -1 }).goals).toHaveLength(2);
    expect(applyChange(project, { kind: "deleteGoal", goalId: 7 }).goals).toHaveLength(0);
    expect(
      applyChange(project, { kind: "milestoneProgress", milestoneId: 8, progress: 90 }).milestones[0].progress
    ).toBe(90);
    const removed = applyChange(project, { kind: "deleteMilestone", milestoneId: 8 });
    expect(removed.milestones).toHaveLength(0);
    expect(removed.timeline).toHaveLength(0);
  });
});
