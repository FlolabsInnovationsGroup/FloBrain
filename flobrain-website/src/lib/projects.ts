// Create Project form logic. Pure functions, shared by the form, the screen and tests.
import type { CreateProjectPayload, ProjectStatusApi } from "./v2-api";
import type { TaskPriority } from "@/types/task";

export const PROJECT_NAME_MAX_LENGTH = 255;
export const PROJECT_DESCRIPTION_MAX_LENGTH = 1000;

/** Statuses the backend accepts (projects.Project.STATUS_CHOICES). */
export const PROJECT_STATUS_OPTIONS: readonly { value: ProjectStatusApi; label: string }[] = [
  { value: "on_track", label: "On Track" },
  { value: "at_risk", label: "At Risk" },
  { value: "completed", label: "Completed" },
];

export type CreateProjectFormState = {
  name: string;
  /** Team id from GET /api/teams/, as a string for the <select>. */
  teamId: string;
  description: string;
  /** User UUID; sent as team_lead_id. */
  projectManagerId: string;
  /** YYYY-MM-DD or "" */
  targetDate: string;
  priority: TaskPriority;
  status: ProjectStatusApi;
  memberIds: string[];
};

export type CreateProjectField = "name" | "teamId" | "targetDate";
export type CreateProjectErrors = Partial<Record<CreateProjectField, string>>;

/** Focus order for the first invalid field. */
export const CREATE_PROJECT_FIELD_ORDER: readonly CreateProjectField[] = [
  "name",
  "teamId",
  "targetDate",
];

export function emptyCreateProjectForm(): CreateProjectFormState {
  return {
    name: "",
    teamId: "",
    description: "",
    projectManagerId: "",
    targetDate: "",
    priority: "high",
    status: "on_track",
    memberIds: [],
  };
}

function isValidISODate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(year, month - 1, day);
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day;
}

export function validateCreateProject(
  form: CreateProjectFormState,
  today: string,
): CreateProjectErrors {
  const errors: CreateProjectErrors = {};
  if (!form.name.trim()) errors.name = "Enter a project name.";
  if (!form.teamId) errors.teamId = "Choose a team.";
  if (form.targetDate) {
    if (!isValidISODate(form.targetDate)) errors.targetDate = "Enter a valid date.";
    // ISO dates compare correctly as strings.
    else if (form.targetDate < today) errors.targetDate = "Choose today or a later date.";
  }
  return errors;
}

/**
 * Body for POST /api/projects/. The backend has no fields yet for description,
 * priority or members, so those stay in the form until the API supports them.
 */
export function toCreateProjectPayload(form: CreateProjectFormState): CreateProjectPayload {
  return {
    name: form.name.trim(),
    team_id: Number(form.teamId),
    team_lead_id: form.projectManagerId || null,
    status: form.status,
    target_date: form.targetDate || null,
  };
}
