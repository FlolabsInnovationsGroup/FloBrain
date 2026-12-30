/**
 * Projects API (backend: projects/views.py, projects/serializers.py).
 *
 *   GET    /api/projects/?team_id=&status=&search=   projects on my teams (admins: all),
 *                                                    paginated: {results, pagination}
 *   POST   /api/projects/                            create (team lead or admin)
 *   GET    /api/projects/{id}/                       detail with goals, milestones, timeline
 *   PATCH  /api/projects/{id}/                       edit (team lead, project lead, admin)
 *   DELETE /api/projects/{id}/                       delete (team lead or admin)
 *   POST/PATCH/DELETE /api/projects/{id}/goals/[{goal_id}/]
 *   POST/PATCH/DELETE /api/projects/{id}/milestones/[{ms_id}/]
 *
 * Errors are DRF-style ({"detail"} or {field: [msg]}); use apiErrorMessage.
 */

import { apiClient } from "../axios";
import type { Paginated } from "./common";

/** Field limits from ProjectWriteSerializer / Goal / Milestone serializers. */
export const PROJECT_NAME_MAX_LENGTH = 255;
export const PROJECT_DESCRIPTION_MAX_LENGTH = 1000;
export const PROJECT_TYPE_MAX_LENGTH = 100;
export const PROJECT_MAX_MEMBERS = 100;
export const PROJECT_ITEM_LABEL_MAX_LENGTH = 255;
export const PROJECT_MAX_GOALS = 50;
export const PROJECT_MAX_MILESTONES = 50;

/** Stored values of projects.Project.status. */
export type ProjectStatusApi = "on_track" | "at_risk" | "completed";
export type ProjectPriorityApi = "low" | "medium" | "high";

/** One row of GET /api/projects/. */
export type ProjectApi = {
  id: number;
  name: string;
  team: string;
  team_id: number;
  team_lead: string;
  team_lead_id: string | null;
  interns: number;
  progress: number;
  status: ProjectStatusApi;
  status_label: string;
  priority: ProjectPriorityApi;
  /** YYYY-MM-DD */
  target_date: string | null;
};

export type ProjectPersonApi = { id: string; name: string };

export type ProjectGoalApi = { id: number; label: string; done: boolean };

export type ProjectMilestoneApi = {
  id: number;
  label: string;
  progress: number;
  /** YYYY-MM-DD */
  target_date: string | null;
};

export type ProjectTimelineStageApi = {
  id: number;
  label: string;
  date: string;
  state: "done" | "current" | "upcoming";
};

export type ProjectDetailApi = ProjectApi & {
  description: string;
  project_type: string;
  tasks: number;
  open_tasks: number;
  done_tasks: number;
  members: ProjectPersonApi[];
  goals: ProjectGoalApi[];
  milestones: ProjectMilestoneApi[];
  timeline: ProjectTimelineStageApi[];
  created_by: ProjectPersonApi | null;
  created_at: string;
  updated_at: string;
  can_edit: boolean;
  /** Team lead or admin; a project lead alone may edit but not delete. */
  can_delete: boolean;
};

export type CreateProjectPayload = {
  name: string;
  team_id: number;
  /** User UUID of the project manager. */
  team_lead_id: string | null;
  status: ProjectStatusApi;
  /** YYYY-MM-DD */
  target_date: string | null;
  description?: string;
  project_type?: string;
  priority?: ProjectPriorityApi;
  member_ids?: string[];
};

/** PATCH body: the team can't change after create. */
export type UpdateProjectPayload = Partial<Omit<CreateProjectPayload, "team_id">> & {
  progress?: number;
};

export type GoalPayload = { label?: string; done?: boolean };
export type MilestonePayload = { label?: string; progress?: number; target_date?: string | null };

/** List key equals v2Keys.projects so the dashboard and timer refresh too. */
export const projectsKeys = {
  all: ["v2", "projects"] as const,
  detail: (id: string | number) => ["v2", "projects", "detail", String(id)] as const,
  deadlines: ["v2", "projects", "deadlines"] as const,
};

const base = (id: string | number) => `/api/projects/${encodeURIComponent(String(id))}/`;

/** Largest page the backend allows for GET /api/projects/. */
const PROJECTS_PAGE_SIZE = 100;

/** Every project I can see. The endpoint is paginated, so all pages are loaded. */
export async function fetchProjects(): Promise<ProjectApi[]> {
  const projects: ProjectApi[] = [];
  for (let page = 1; ; page += 1) {
    const { data } = await apiClient.get<Paginated<ProjectApi>>("/api/projects/", {
      params: { page, page_size: PROJECTS_PAGE_SIZE },
    });
    projects.push(...data.results);
    if (!data.pagination.has_next) return projects;
  }
}

export async function fetchProject(id: string | number): Promise<ProjectDetailApi> {
  const { data } = await apiClient.get<ProjectDetailApi>(base(id));
  return data;
}

export async function createProject(payload: CreateProjectPayload): Promise<ProjectDetailApi> {
  const { data } = await apiClient.post<ProjectDetailApi>("/api/projects/", payload);
  return data;
}

export async function updateProject(
  id: string | number,
  payload: UpdateProjectPayload
): Promise<ProjectDetailApi> {
  const { data } = await apiClient.patch<ProjectDetailApi>(base(id), payload);
  return data;
}

export async function deleteProject(id: string | number): Promise<void> {
  await apiClient.delete(base(id));
}

export async function createGoal(projectId: string | number, label: string): Promise<ProjectGoalApi> {
  const { data } = await apiClient.post<ProjectGoalApi>(`${base(projectId)}goals/`, { label });
  return data;
}

export async function updateGoal(
  projectId: string | number,
  goalId: number,
  payload: GoalPayload
): Promise<ProjectGoalApi> {
  const { data } = await apiClient.patch<ProjectGoalApi>(`${base(projectId)}goals/${goalId}/`, payload);
  return data;
}

export async function deleteGoal(projectId: string | number, goalId: number): Promise<void> {
  await apiClient.delete(`${base(projectId)}goals/${goalId}/`);
}

export async function createMilestone(
  projectId: string | number,
  payload: MilestonePayload & { label: string }
): Promise<ProjectMilestoneApi> {
  const { data } = await apiClient.post<ProjectMilestoneApi>(`${base(projectId)}milestones/`, payload);
  return data;
}

export async function updateMilestone(
  projectId: string | number,
  milestoneId: number,
  payload: MilestonePayload
): Promise<ProjectMilestoneApi> {
  const { data } = await apiClient.patch<ProjectMilestoneApi>(
    `${base(projectId)}milestones/${milestoneId}/`,
    payload
  );
  return data;
}

export async function deleteMilestone(projectId: string | number, milestoneId: number): Promise<void> {
  await apiClient.delete(`${base(projectId)}milestones/${milestoneId}/`);
}

// ─── Deadlines & milestones widget ────────────────────────────────────────────

export type DeadlineItem = {
  id: string;
  projectId: number;
  projectName: string;
  /** Milestone label, or the project name for a project deadline. */
  label: string;
  type: "Milestone" | "Deadline";
  team: string;
  /** YYYY-MM-DD */
  targetDate: string;
};

/** How many project details are loaded for the widget (one request each). */
export const DEADLINES_PROJECT_LIMIT = 20;

/**
 * Open milestones and project deadlines, soonest first.
 * The list endpoint has no milestones, so details are loaded for up to
 * DEADLINES_PROJECT_LIMIT open projects; a failed detail is skipped.
 */
export async function fetchUpcomingDeadlines(limit = 10): Promise<DeadlineItem[]> {
  const projects = (await fetchProjects()).filter((project) => project.status !== "completed");
  const items: DeadlineItem[] = [];
  for (const project of projects) {
    if (project.target_date) {
      items.push({
        id: `deadline-${project.id}`,
        projectId: project.id,
        projectName: project.name,
        label: project.name,
        type: "Deadline",
        team: project.team,
        targetDate: project.target_date,
      });
    }
  }
  const details = await Promise.allSettled(
    projects.slice(0, DEADLINES_PROJECT_LIMIT).map((project) => fetchProject(project.id))
  );
  for (const result of details) {
    if (result.status !== "fulfilled") continue;
    const project = result.value;
    for (const milestone of project.milestones) {
      if (!milestone.target_date || milestone.progress >= 100) continue;
      items.push({
        id: `milestone-${milestone.id}`,
        projectId: project.id,
        projectName: project.name,
        label: milestone.label,
        type: "Milestone",
        team: project.team,
        targetDate: milestone.target_date,
      });
    }
  }
  // ISO dates sort correctly as strings.
  items.sort((a, b) => a.targetDate.localeCompare(b.targetDate) || a.id.localeCompare(b.id));
  return items.slice(0, limit);
}
