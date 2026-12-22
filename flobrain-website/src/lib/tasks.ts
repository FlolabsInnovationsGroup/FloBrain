import type { CreateTaskInput, ProjectPriority, TaskOption, TaskPriority, TaskStatus } from "@/types/task";
import type { TaskWritePayload } from "@/lib/api/tasks";

export type TaskProjectOption = TaskOption & {
  /** Used to prefill the form's team when the project is chosen. */
  teamId?: string;
  /** Used to prefill the form's project manager when the project is chosen. */
  projectManagerId?: string;
};

export type TaskPersonOption = TaskOption & {
  /** Teams the person belongs to. When set, the form only offers people on the chosen team. */
  teamIds?: readonly string[];
};

export type TaskFormOptions = {
  projects: readonly TaskProjectOption[];
  teams: readonly TaskOption[];
  people: readonly TaskPersonOption[];
};

/** People who can be picked for the chosen team (everyone when no team is chosen yet). */
export function peopleForTeam(
  people: readonly TaskPersonOption[],
  teamId: string
): readonly TaskPersonOption[] {
  if (!teamId) return people;
  return people.filter((person) => !person.teamIds || person.teamIds.includes(teamId));
}

export const TASK_PRIORITY_LABELS: Record<TaskPriority, string> = {
  urgent: "Urgent",
  high: "High",
  medium: "Medium",
  low: "Low",
};

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  active: "Active",
  pending: "Pending",
  overdue: "Overdue",
  inactive: "Inactive",
  completed: "Completed",
};

export const TASK_PRIORITY_OPTIONS: readonly { value: TaskPriority; label: string }[] = [
  { value: "urgent", label: TASK_PRIORITY_LABELS.urgent },
  { value: "high", label: TASK_PRIORITY_LABELS.high },
  { value: "medium", label: TASK_PRIORITY_LABELS.medium },
  { value: "low", label: TASK_PRIORITY_LABELS.low },
];

export const PROJECT_PRIORITY_OPTIONS: readonly { value: ProjectPriority; label: string }[] = [
  { value: "high", label: TASK_PRIORITY_LABELS.high },
  { value: "medium", label: TASK_PRIORITY_LABELS.medium },
  { value: "low", label: TASK_PRIORITY_LABELS.low },
];

/** Overdue is derived from the due date, and completed is set later, so neither is offered at creation. */
export const CREATABLE_TASK_STATUSES: readonly TaskStatus[] = ["active", "pending"];

/** Form state. List sections are plain text here, one item per line. */
export type CreateTaskFormState = {
  title: string;
  projectId: string;
  projectManagerId: string;
  dueDate: string;
  teamId: string;
  description: string;
  objective: string;
  context: string;
  requirements: string;
  steps: string;
  deliverables: string;
  acceptanceCriteria: string;
  priority: TaskPriority;
  status: TaskStatus;
  assigneeIds: string[];
};

export type CreateTaskField =
  | "title"
  | "projectId"
  | "projectManagerId"
  | "dueDate"
  | "teamId"
  | "description";

export type CreateTaskErrors = Partial<Record<CreateTaskField, string>>;

/** Visual order of the required fields, used to focus the first invalid one. */
export const CREATE_TASK_FIELD_ORDER: readonly CreateTaskField[] = [
  "title",
  "projectId",
  "projectManagerId",
  "dueDate",
  "teamId",
  "description",
];

export const TASK_TITLE_MAX_LENGTH = 120;
export const TASK_DESCRIPTION_MAX_LENGTH = 10000;
export const TASK_SECTION_TEXT_MAX_LENGTH = 5000;

export function emptyCreateTaskForm(): CreateTaskFormState {
  return {
    title: "",
    projectId: "",
    projectManagerId: "",
    dueDate: "",
    teamId: "",
    description: "",
    objective: "",
    context: "",
    requirements: "",
    steps: "",
    deliverables: "",
    acceptanceCriteria: "",
    priority: "high",
    status: "active",
    assigneeIds: [],
  };
}

function pad(value: number): string {
  return String(value).padStart(2, "0");
}

/** Today's date in the user's local timezone as YYYY-MM-DD. */
export function todayISO(now: Date = new Date()): string {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function isValidISODate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(year, month - 1, day);
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day;
}

export function validateCreateTask(
  form: CreateTaskFormState,
  today: string = todayISO()
): CreateTaskErrors {
  const errors: CreateTaskErrors = {};
  const title = form.title.trim();

  if (!title) errors.title = "Enter a task name.";
  else if (title.length > TASK_TITLE_MAX_LENGTH) {
    errors.title = `Task name must be ${TASK_TITLE_MAX_LENGTH} characters or fewer.`;
  }
  if (!form.projectId) errors.projectId = "Choose a project.";
  if (!form.projectManagerId) errors.projectManagerId = "Choose a project manager.";
  if (!form.dueDate) errors.dueDate = "Choose a target due date.";
  else if (!isValidISODate(form.dueDate)) errors.dueDate = "Enter a valid date.";
  else if (form.dueDate < today) errors.dueDate = "The due date cannot be in the past.";
  if (!form.teamId) errors.teamId = "Choose a team.";
  if (!form.description.trim()) errors.description = "Enter a description.";
  else if (form.description.trim().length > TASK_DESCRIPTION_MAX_LENGTH) {
    errors.description = `Description must be ${TASK_DESCRIPTION_MAX_LENGTH} characters or fewer.`;
  }

  return errors;
}

/** One item per line. Trims each line and drops blanks. */
export function splitLines(text: string): string[] {
  return text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
}

export function toCreateTaskInput(form: CreateTaskFormState): CreateTaskInput {
  return {
    title: form.title.trim(),
    description: form.description.trim(),
    projectId: form.projectId,
    teamId: form.teamId,
    projectManagerId: form.projectManagerId,
    assigneeIds: [...form.assigneeIds],
    dueDate: form.dueDate,
    priority: form.priority,
    status: form.status,
    sections: {
      objective: form.objective.trim(),
      context: form.context.trim(),
      requirements: splitLines(form.requirements),
      steps: splitLines(form.steps),
      deliverables: splitLines(form.deliverables),
      acceptanceCriteria: splitLines(form.acceptanceCriteria),
    },
  };
}

/** Formats an ISO date (YYYY-MM-DD) for display, e.g. "Mar 5, 2026". Returns the input if invalid. */
export function formatDueDate(iso: string): string {
  if (!isValidISODate(iso)) return iso;
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

/** Body of POST /api/tasks/teams/{team_id}/tasks/ for a validated create-task form. */
export function toTaskWritePayload(input: CreateTaskInput): TaskWritePayload {
  const projectId = Number(input.projectId);
  return {
    title: input.title,
    description: input.description,
    priority: input.priority,
    // "active" / "pending" are accepted as aliases of in_progress / todo.
    status: input.status === "overdue" ? "pending" : input.status,
    due_date: input.dueDate || null,
    project_id: Number.isSafeInteger(projectId) && projectId > 0 ? projectId : null,
    project_manager_id: input.projectManagerId || null,
    assignee_ids: [...input.assigneeIds],
    sections: {
      objective: input.sections.objective.slice(0, TASK_SECTION_TEXT_MAX_LENGTH),
      context: input.sections.context.slice(0, TASK_SECTION_TEXT_MAX_LENGTH),
      requirements: input.sections.requirements.slice(0, 50),
      steps: input.sections.steps.slice(0, 50),
      deliverables: input.sections.deliverables.slice(0, 50),
      acceptance_criteria: input.sections.acceptanceCriteria.slice(0, 50),
    },
  };
}
