import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post, patch, del } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  del: vi.fn(),
}));
vi.mock("../axios", () => ({ apiClient: { get, post, patch, delete: del } }));

import {
  createGoal,
  createMilestone,
  createProject,
  deleteGoal,
  deleteMilestone,
  deleteProject,
  fetchProject,
  fetchProjects,
  fetchUpcomingDeadlines,
  projectsKeys,
  updateGoal,
  updateMilestone,
  updateProject,
  type ProjectApi,
  type ProjectDetailApi,
} from "./projects";
import { fetchTaskFormProjects } from "./tasks";
import { v2Keys } from "../v2-api";

function row(overrides: Partial<ProjectApi> = {}): ProjectApi {
  return {
    id: 1,
    name: "FloHealth",
    team: "Design",
    team_id: 3,
    team_lead: "Amara",
    team_lead_id: null,
    interns: 0,
    progress: 0,
    status: "on_track",
    status_label: "On Track",
    priority: "medium",
    target_date: null,
    ...overrides,
  };
}

function detail(overrides: Partial<ProjectDetailApi> = {}): ProjectDetailApi {
  return {
    ...row(),
    description: "",
    project_type: "",
    tasks: 0,
    open_tasks: 0,
    done_tasks: 0,
    members: [],
    goals: [],
    milestones: [],
    timeline: [],
    created_by: null,
    created_at: "",
    updated_at: "",
    can_edit: true,
    can_delete: true,
    ...overrides,
  };
}

/** One page of GET /api/projects/, as the backend sends it. */
function projectsPage(results: ProjectApi[], page = 1, totalPages = 1) {
  return {
    data: {
      results,
      pagination: {
        count: results.length,
        page,
        page_size: 100,
        total_pages: totalPages,
        has_next: page < totalPages,
        has_previous: page > 1,
      },
    },
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  get.mockResolvedValue(projectsPage([]));
  post.mockResolvedValue({ data: { id: 1 } });
  patch.mockResolvedValue({ data: { id: 1 } });
  del.mockResolvedValue({ data: undefined });
});

describe("projects api", () => {
  it("keeps the list key used by the dashboard and timer", () => {
    expect(projectsKeys.all).toEqual(v2Keys.projects);
  });

  it("calls the project endpoints", async () => {
    await fetchProjects();
    expect(get).toHaveBeenCalledWith("/api/projects/", { params: { page: 1, page_size: 100 } });
    await fetchProject(7);
    expect(get).toHaveBeenLastCalledWith("/api/projects/7/");
    const payload = {
      name: "P",
      team_id: 3,
      team_lead_id: null,
      status: "on_track" as const,
      target_date: null,
    };
    await createProject(payload);
    expect(post).toHaveBeenCalledWith("/api/projects/", payload);
    await updateProject(7, { status: "at_risk" });
    expect(patch).toHaveBeenCalledWith("/api/projects/7/", { status: "at_risk" });
    await deleteProject(7);
    expect(del).toHaveBeenCalledWith("/api/projects/7/");
  });

  it("returns a plain array with the projects from every page", async () => {
    get
      .mockResolvedValueOnce(projectsPage([row({ id: 1 }), row({ id: 2 })], 1, 2))
      .mockResolvedValueOnce(projectsPage([row({ id: 3 })], 2, 2));
    const projects = await fetchProjects();
    expect(projects.map((project) => project.id)).toEqual([1, 2, 3]);
    expect(get).toHaveBeenCalledTimes(2);
    expect(get).toHaveBeenLastCalledWith("/api/projects/", { params: { page: 2, page_size: 100 } });
  });

  it("gives the Create Task form a plain array too", async () => {
    get.mockResolvedValueOnce(projectsPage([row({ id: 5 })]));
    expect((await fetchTaskFormProjects()).map((project) => project.id)).toEqual([5]);
  });

  it("calls the goal and milestone endpoints", async () => {
    await createGoal(7, "Ship");
    expect(post).toHaveBeenCalledWith("/api/projects/7/goals/", { label: "Ship" });
    await updateGoal(7, 2, { done: true });
    expect(patch).toHaveBeenCalledWith("/api/projects/7/goals/2/", { done: true });
    await deleteGoal(7, 2);
    expect(del).toHaveBeenCalledWith("/api/projects/7/goals/2/");
    await createMilestone(7, { label: "Beta", progress: 10, target_date: "2027-01-01" });
    expect(post).toHaveBeenLastCalledWith("/api/projects/7/milestones/", {
      label: "Beta",
      progress: 10,
      target_date: "2027-01-01",
    });
    await updateMilestone(7, 4, { progress: 50 });
    expect(patch).toHaveBeenLastCalledWith("/api/projects/7/milestones/4/", { progress: 50 });
    await deleteMilestone(7, 4);
    expect(del).toHaveBeenLastCalledWith("/api/projects/7/milestones/4/");
  });

  it("merges open milestones and deadlines, soonest first, skipping failed details", async () => {
    get.mockImplementation((url: string) => {
      if (url === "/api/projects/")
        return Promise.resolve(
          projectsPage([
            row({ id: 1, name: "A", target_date: "2027-05-01" }),
            row({ id: 2, name: "B", status: "completed", target_date: "2027-01-01" }),
            row({ id: 3, name: "C" }),
          ])
        );
      if (url === "/api/projects/1/")
        return Promise.resolve({
          data: detail({
            id: 1,
            name: "A",
            milestones: [
              { id: 10, label: "Beta", progress: 40, target_date: "2027-02-01" },
              { id: 11, label: "Done", progress: 100, target_date: "2027-01-15" },
              { id: 12, label: "Undated", progress: 0, target_date: null },
            ],
          }),
        });
      return Promise.reject(new Error("boom"));
    });

    const items = await fetchUpcomingDeadlines();
    expect(items.map((item) => [item.type, item.label, item.targetDate])).toEqual([
      ["Milestone", "Beta", "2027-02-01"],
      ["Deadline", "A", "2027-05-01"],
    ]);
    // The completed project's detail is never requested.
    expect(get).not.toHaveBeenCalledWith("/api/projects/2/");
  });
});
