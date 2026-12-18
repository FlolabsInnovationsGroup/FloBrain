// Create Project form logic. Pure functions, shared by the form, the screen and tests.
import {
  PROJECT_DESCRIPTION_MAX_LENGTH,
  PROJECT_ITEM_LABEL_MAX_LENGTH,
  PROJECT_MAX_MEMBERS,
  PROJECT_NAME_MAX_LENGTH,
  PROJECT_TYPE_MAX_LENGTH,
  type CreateProjectPayload,
  type ProjectDetailApi,
  type ProjectStatusApi,
  type UpdateProjectPayload,
} from "./api/projects";
import type { ProjectPriority } from "@/types/task";

export {
  PROJECT_DESCRIPTION_MAX_LENGTH,
  PROJECT_ITEM_LABEL_MAX_LENGTH,
  PROJECT_NAME_MAX_LENGTH,
  PROJECT_TYPE_MAX_LENGTH,
};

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
  priority: ProjectPriority;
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
  else if (form.name.trim().length > PROJECT_NAME_MAX_LENGTH)
    errors.name = `Use at most ${PROJECT_NAME_MAX_LENGTH} characters.`;
  if (!form.teamId) errors.teamId = "Choose a team.";
  if (form.targetDate) {
    if (!isValidISODate(form.targetDate)) errors.targetDate = "Enter a valid date.";
    // ISO dates compare correctly as strings.
    else if (form.targetDate < today) errors.targetDate = "Choose today or a later date.";
  }
  return errors;
}

/** Body for POST /api/projects/. People must belong to the chosen team. */
export function toCreateProjectPayload(form: CreateProjectFormState): CreateProjectPayload {
  return {
    name: form.name.trim(),
    team_id: Number(form.teamId),
    team_lead_id: form.projectManagerId || null,
    status: form.status,
    target_date: form.targetDate || null,
    description: form.description.trim().slice(0, PROJECT_DESCRIPTION_MAX_LENGTH),
    priority: form.priority,
    member_ids: [...new Set(form.memberIds)].slice(0, PROJECT_MAX_MEMBERS),
  };
}

// ─── Edit project ─────────────────────────────────────────────────────────────

export type EditProjectFormState = {
  name: string;
  description: string;
  projectType: string;
  projectManagerId: string;
  targetDate: string;
  priority: ProjectPriority;
  status: ProjectStatusApi;
};

export type EditProjectField = "name" | "description" | "projectType" | "targetDate";
export type EditProjectErrors = Partial<Record<EditProjectField, string>>;

export function editFormFromProject(project: ProjectDetailApi): EditProjectFormState {
  return {
    name: project.name,
    description: project.description ?? "",
    projectType: project.project_type ?? "",
    projectManagerId: project.team_lead_id ?? "",
    targetDate: project.target_date ?? "",
    priority: project.priority,
    status: project.status,
  };
}

/** An existing project may already be overdue, so past dates are allowed here. */
export function validateEditProject(form: EditProjectFormState): EditProjectErrors {
  const errors: EditProjectErrors = {};
  const name = form.name.trim();
  if (!name) errors.name = "Enter a project name.";
  else if (name.length > PROJECT_NAME_MAX_LENGTH)
    errors.name = `Use at most ${PROJECT_NAME_MAX_LENGTH} characters.`;
  if (form.description.trim().length > PROJECT_DESCRIPTION_MAX_LENGTH)
    errors.description = `Use at most ${PROJECT_DESCRIPTION_MAX_LENGTH} characters.`;
  if (form.projectType.trim().length > PROJECT_TYPE_MAX_LENGTH)
    errors.projectType = `Use at most ${PROJECT_TYPE_MAX_LENGTH} characters.`;
  if (form.targetDate && !isValidISODate(form.targetDate)) errors.targetDate = "Enter a valid date.";
  return errors;
}

export function toUpdateProjectPayload(form: EditProjectFormState): UpdateProjectPayload {
  return {
    name: form.name.trim(),
    description: form.description.trim(),
    project_type: form.projectType.trim(),
    team_lead_id: form.projectManagerId || null,
    target_date: form.targetDate || null,
    priority: form.priority,
    status: form.status,
  };
}

/** Validates a goal or milestone label; returns an error message or null. */
export function validateItemLabel(label: string): string | null {
  const trimmed = label.trim();
  if (!trimmed) return "Enter a label.";
  if (trimmed.length > PROJECT_ITEM_LABEL_MAX_LENGTH)
    return `Use at most ${PROJECT_ITEM_LABEL_MAX_LENGTH} characters.`;
  return null;
}

/** Milestone progress must be a whole number 0-100. */
export function parseProgress(value: string): number | null {
  if (!/^\d{1,3}$/.test(value.trim())) return null;
  const n = Number(value);
  return n >= 0 && n <= 100 ? n : null;
}
