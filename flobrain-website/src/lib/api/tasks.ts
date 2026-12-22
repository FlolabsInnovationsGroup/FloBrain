/**
 * Tasks API (backend: tasks/urls.py, tasks/report_urls.py).
 *
 * Boards       GET /api/tasks/personal/ · GET /api/tasks/teams/{team_id}/
 *              POST .../tasks/ · PATCH/DELETE .../tasks/{id}/
 * Task         GET/PATCH /api/tasks/{id}/ · POST/DELETE /api/tasks/{id}/assign/
 * Comments     GET/POST /api/tasks/{id}/comments/ · DELETE .../comments/{cid}/
 * Resources    GET/POST /api/tasks/{id}/resources/ · DELETE .../resources/{rid}/
 * Updates      GET/POST /api/tasks/{id}/updates/ · DELETE .../updates/{uid}/
 *              GET .../updates/{uid}/files/{fid}/ (download)
 * Submission   GET/POST /api/tasks/{id}/submission/ · PUT .../submission/draft/
 *              POST .../submission/review/ · GET .../submission/files/{fid}/ (download)
 * Ideas        GET/POST /api/tasks/{id}/ideas/ · DELETE .../ideas/{iid}/
 * Report       GET /api/reports/tasks/?scope=&team_id=
 *
 * All user text from these endpoints is plain text: render it as text, never as HTML.
 */

import { apiClient } from "../axios";
import { downloadFile } from "./common";
import type {
  Task,
  TaskPriority,
  TaskStatus,
  TaskWorkflowStatus,
} from "@/types/task";

// ─── Limits (mirror the backend validators) ───────────────────────────────────

export const TASK_TITLE_MAX = 255;
export const TASK_COMMENT_MAX = 10000;
export const TASK_IDEA_MAX = 2000;
export const TASK_RESOURCE_TITLE_MAX = 255;
export const TASK_RESOURCE_URL_MAX = 2048;
export const TASK_RESOURCE_NOTES_MAX = 2000;
export const TASK_UPDATE_TEXT_MAX = 5000;
export const TASK_SUBMISSION_NOTE_MAX = 5000;
export const TASK_SUBMISSION_URL_MAX = 2000;
export const TASK_SUBMISSION_TITLE_MAX = 255;
export const TASK_REVIEW_MESSAGE_MAX = 5000;
export const TASK_REVIEW_CHANGES_MAX_ITEMS = 20;
export const TASK_REVIEW_CHANGE_MAX = 500;
/** settings.TASK_UPDATE_FILE_MAX_BYTES */
export const TASK_FILE_MAX_BYTES = 10 * 1024 * 1024;
/** settings.TASK_UPDATE_MAX_FILES */
export const TASK_MAX_FILES = 5;
/** collab_views.ALLOWED_UPLOADS */
export const TASK_FILE_EXTENSIONS = [
  "csv",
  "docx",
  "gif",
  "jpeg",
  "jpg",
  "md",
  "pdf",
  "png",
  "pptx",
  "txt",
  "webp",
  "xlsx",
] as const;
export const TASK_FILE_ACCEPT = TASK_FILE_EXTENSIONS.map((ext) => `.${ext}`).join(",");

// ─── Types ────────────────────────────────────────────────────────────────────

/** Stored Task.status values (kanban columns). */
export type TaskBoardStatus = "backlog" | "todo" | "in_progress" | "in_review" | "done" | "blocked";

export const TASK_BOARD_STATUSES: readonly TaskBoardStatus[] = [
  "backlog",
  "todo",
  "in_progress",
  "in_review",
  "done",
  "blocked",
];

export const TASK_BOARD_STATUS_LABELS: Record<TaskBoardStatus, string> = {
  backlog: "Backlog",
  todo: "To Do",
  in_progress: "In Progress",
  in_review: "In Review",
  done: "Done",
  blocked: "Blocked",
};

export type TaskPriorityApi = "low" | "medium" | "high" | "urgent";

/** `ui_status`: the V2 status vocabulary computed by the backend. */
export type TaskUiStatusApi = TaskStatus;

/** UI statuses the write endpoints accept as aliases (overdue is derived). */
export type TaskWritableUiStatus = Exclude<TaskStatus, "overdue">;

export type PersonRefApi = { id: string; name: string };
export type NamedRefApi = { id: number; name: string };

export type TaskSectionsApi = {
  objective?: string;
  context?: string;
  requirements?: string[];
  steps?: string[];
  deliverables?: string[];
  acceptance_criteria?: string[];
};

type TaskRelationsApi = {
  team_info: NamedRefApi | null;
  ui_status: TaskUiStatusApi;
  project_info: NamedRefApi | null;
  project_manager_info: PersonRefApi | null;
  assignees_info: PersonRefApi[];
  created_by_user: PersonRefApi;
  sections: TaskSectionsApi;
};

type TaskCoreApi = TaskRelationsApi & {
  id: number;
  title: string;
  description: string;
  status: TaskBoardStatus;
  priority: TaskPriorityApi;
  /** YYYY-MM-DD */
  due_date: string | null;
  created_at: string;
  updated_at: string;
};

/** tasks.serializers.TaskSerializer (board views, create/update responses). */
export type BoardTaskApi = TaskCoreApi & { completed_at: string | null };

export type TaskBoardApi = {
  id: number;
  name: string;
  board_type: "personal" | "team";
  created_at: string;
  tasks: Record<TaskBoardStatus, BoardTaskApi[]>;
};

/** tasks.assignment_serializers.AssignmentTaskSerializer (assigned-to-me, created-by-me, assign). */
export type AssignmentTaskApi = TaskCoreApi & {
  board: { id: number; name: string; board_type: "personal" | "team" };
  /** Creator's user id. */
  created_by: string;
  assigned_to: PersonRefApi | null;
};

export type TaskCommentKind = "general" | "feedback" | "question" | "blocker";

export const TASK_COMMENT_KIND_LABELS: Record<TaskCommentKind, string> = {
  general: "General",
  feedback: "Feedback",
  question: "Question",
  blocker: "Blocker",
};

/** tasks.serializers.TaskDetailSerializer (GET/PATCH /api/tasks/{id}/). */
export type TaskDetailApi = TaskCoreApi & {
  board: number;
  created_by: string;
  assigned_to: string | null;
  completed_at: string | null;
  completed_by: string | null;
  project: number | null;
  project_manager: string | null;
  comments: { id: number; author_name: string; body: string; kind: TaskCommentKind; created_at: string }[];
};

export type TaskCommentApi = {
  id: number;
  /** Author's user id. */
  author: string;
  author_name: string;
  body: string;
  kind: TaskCommentKind;
  created_at: string;
};

export type TaskResourceApi = {
  id: number;
  title: string;
  url: string;
  notes: string;
  created_by: PersonRefApi | null;
  created_at: string;
};

export type TaskUpdateFileApi = {
  id: number;
  name: string;
  content_type: string;
  size: number;
  download_url: string;
};

export type TaskProgressUpdateApi = {
  id: number;
  author: PersonRefApi;
  progress: string;
  next_steps: string;
  percent_complete: number | null;
  files: TaskUpdateFileApi[];
  created_at: string;
};

export type SubmissionFileApi = {
  id: number;
  name: string;
  /** Human readable, e.g. "2.4 MB". */
  size: string;
  size_bytes: number;
  content_type: string;
  download_url: string;
};

export type SubmissionReviewApi = {
  decision: "approved" | "changes_requested";
  reviewer: PersonRefApi | null;
  reviewed_at: string;
  message: string;
  requested_changes: string[];
};

export type SubmissionVersionApi = {
  id: number;
  version: number;
  status: "draft" | "submitted" | "changes_requested" | "approved";
  submitted_by: PersonRefApi;
  submitted_at: string | null;
  deliverable_url: string;
  deliverable_title: string;
  deliverable_kind: string;
  note: string;
  files: SubmissionFileApi[];
  review: SubmissionReviewApi | null;
};

export type SubmissionStateApi = {
  workflow_status: TaskWorkflowStatus;
  version: number;
  reviewer: PersonRefApi | null;
  current: SubmissionVersionApi | null;
  previous: SubmissionVersionApi | null;
  history: SubmissionVersionApi[];
  draft: SubmissionVersionApi | null;
  can_submit: boolean;
  can_review: boolean;
};

export type TaskIdeaApi = {
  id: number;
  body: string;
  author: PersonRefApi;
  created_at: string;
};

export type TaskReportApi = {
  accomplishments: { id: number; title: string; completed_by: string | null; completed_at: string | null }[];
  blockers: { id: number; title: string; assigned_to: string | null; due_date: string | null; board: string }[];
  upcoming_deadlines: {
    id: number;
    title: string;
    due_date: string;
    priority: TaskPriorityApi;
    assigned_to: string | null;
  }[];
};

export type TaskReportQuery = { scope?: "personal" | "team" | "all"; team_id?: number };

/** Rows of GET /api/projects/ used by the create-task form. */
export type TaskFormProjectApi = {
  id: number;
  name: string;
  team_id: number;
  team_lead_id: string | null;
};

export type TaskBoardScope = { kind: "personal" } | { kind: "team"; teamId: number };

/** Body of POST .../tasks/ and PATCH /api/tasks/{id}/ (TaskWriteSerializer). */
export type TaskWritePayload = {
  title?: string;
  description?: string;
  status?: TaskBoardStatus | TaskWritableUiStatus;
  priority?: TaskPriorityApi;
  due_date?: string | null;
  project_id?: number | null;
  project_manager_id?: string | null;
  assignee_ids?: string[];
  sections?: TaskSectionsApi;
};

/** Body of the board PATCH endpoints (TaskUpdateSerializer): stored statuses only. */
export type BoardTaskUpdatePayload = {
  title?: string;
  description?: string;
  status?: TaskBoardStatus;
  priority?: TaskPriorityApi;
  due_date?: string | null;
  assigned_to?: string | null;
};

export type ProgressUpdateInput = {
  progress: string;
  next_steps?: string;
  percent_complete?: number | null;
  files?: readonly File[];
};

export type SubmissionInput = {
  deliverable_url: string;
  note: string;
  deliverable_title?: string;
  deliverable_kind?: string;
  files?: readonly File[];
};

export type ReviewInput = {
  decision: "approved" | "changes_requested";
  message: string;
  requested_changes: string[];
};

// ─── Query keys ───────────────────────────────────────────────────────────────

export const tasksKeys = {
  all: ["tasks"] as const,
  board: (scope: TaskBoardScope) =>
    scope.kind === "personal"
      ? (["tasks", "board", "personal"] as const)
      : (["tasks", "board", "team", scope.teamId] as const),
  detail: (id: number) => ["tasks", "detail", id] as const,
  comments: (id: number) => ["tasks", "detail", id, "comments"] as const,
  resources: (id: number) => ["tasks", "detail", id, "resources"] as const,
  updates: (id: number) => ["tasks", "detail", id, "updates"] as const,
  submission: (id: number) => ["tasks", "detail", id, "submission"] as const,
  ideas: (id: number) => ["tasks", "detail", id, "ideas"] as const,
  report: (query: TaskReportQuery) => ["tasks", "report", query] as const,
  formProjects: ["tasks", "form-projects"] as const,
};

// ─── Helpers ──────────────────────────────────────────────────────────────────

function boardPath(scope: TaskBoardScope): string {
  return scope.kind === "personal" ? "/api/tasks/personal/" : `/api/tasks/teams/${scope.teamId}/`;
}

function id(value: number): number {
  if (!Number.isSafeInteger(value) || value <= 0) throw new Error("Invalid id.");
  return value;
}

/** Parses a route segment into a positive integer task id, or null. */
export function parseTaskId(value: string): number | null {
  if (!/^\d{1,12}$/.test(value)) return null;
  const parsed = Number(value);
  return parsed > 0 ? parsed : null;
}

/** True for absolute http(s) URLs only. */
export function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return (url.protocol === "http:" || url.protocol === "https:") && Boolean(url.host);
  } catch {
    return false;
  }
}

/** Link safe to render in href, or null (blocks javascript:, data:, relative links...). */
export function safeHref(value: string | null | undefined): string | null {
  if (!value) return null;
  return isHttpUrl(value.trim()) ? value.trim() : null;
}

/** Adds https:// to a bare domain the same way the backend does; returns "" if invalid. */
export function normalizeDeliverableUrl(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return "";
  if (trimmed.includes("://")) return isHttpUrl(trimmed) ? trimmed : "";
  const bare = /^[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(:\d{1,5})?([/?#]\S*)?$/;
  return bare.test(trimmed) ? `https://${trimmed}` : "";
}

/** Client-side file check matching the backend (count, size, extension). Returns an error or null. */
export function validateTaskFiles(files: readonly File[]): string | null {
  if (files.length > TASK_MAX_FILES) return `You can attach at most ${TASK_MAX_FILES} files.`;
  for (const file of files) {
    const ext = file.name.includes(".") ? file.name.split(".").pop()?.toLowerCase() ?? "" : "";
    if (!(TASK_FILE_EXTENSIONS as readonly string[]).includes(ext)) {
      return `"${file.name}": file type not allowed. Allowed: ${TASK_FILE_EXTENSIONS.join(", ")}.`;
    }
    if (file.size === 0) return `"${file.name}" is empty.`;
    if (file.size > TASK_FILE_MAX_BYTES) {
      return `"${file.name}" is larger than ${TASK_FILE_MAX_BYTES / (1024 * 1024)} MB.`;
    }
  }
  return null;
}

export function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

function priorityForUi(priority: TaskPriorityApi): TaskPriority {
  return priority;
}

/** Maps any task payload (list, board or detail) to the shared UI Task type. */
export function toUiTask(task: Omit<TaskCoreApi, "status">): Task {
  const sections = task.sections ?? {};
  return {
    id: String(task.id),
    title: task.title,
    description: task.description,
    project: task.project_info
      ? { id: String(task.project_info.id), name: task.project_info.name }
      : { id: "none", name: "No project" },
    team: task.team_info
      ? { id: String(task.team_info.id), name: task.team_info.name }
      : { id: "personal", name: "Personal" },
    projectManager: task.project_manager_info ?? { id: "", name: "—" },
    createdBy: task.created_by_user,
    assignedTo: task.assignees_info ?? [],
    dueDate: task.due_date ?? "",
    priority: priorityForUi(task.priority),
    status: task.ui_status,
    sections: {
      objective: sections.objective ?? "",
      context: sections.context ?? "",
      requirements: sections.requirements ?? [],
      steps: sections.steps ?? [],
      deliverables: sections.deliverables ?? [],
      acceptanceCriteria: sections.acceptance_criteria ?? [],
    },
    createdAt: task.created_at,
    updatedAt: task.updated_at,
  };
}

/** Returns a copy of the board with the task moved to another column (for optimistic updates). */
export function moveTaskInBoard(
  board: TaskBoardApi,
  taskId: number,
  to: TaskBoardStatus
): TaskBoardApi {
  let moving: BoardTaskApi | undefined;
  const tasks = {} as Record<TaskBoardStatus, BoardTaskApi[]>;
  for (const status of TASK_BOARD_STATUSES) {
    const column = board.tasks[status] ?? [];
    tasks[status] = column.filter((task) => {
      if (task.id !== taskId) return true;
      moving = task;
      return false;
    });
  }
  if (!moving) return board;
  tasks[to] = [{ ...moving, status: to }, ...tasks[to]];
  return { ...board, tasks };
}

/** Removes a task from every column (optimistic delete). */
export function removeTaskFromBoard(board: TaskBoardApi, taskId: number): TaskBoardApi {
  const tasks = {} as Record<TaskBoardStatus, BoardTaskApi[]>;
  for (const status of TASK_BOARD_STATUSES) {
    tasks[status] = (board.tasks[status] ?? []).filter((task) => task.id !== taskId);
  }
  return { ...board, tasks };
}

function multipart(fields: Record<string, string | number | null | undefined>, files?: readonly File[]): FormData {
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) {
    if (value === undefined || value === null || value === "") continue;
    form.append(key, String(value));
  }
  for (const file of files ?? []) form.append("files", file);
  return form;
}

// ─── Boards ───────────────────────────────────────────────────────────────────

export async function fetchTaskBoard(scope: TaskBoardScope): Promise<TaskBoardApi> {
  const { data } = await apiClient.get<TaskBoardApi>(boardPath(scope));
  return data;
}

export async function createBoardTask(scope: TaskBoardScope, payload: TaskWritePayload): Promise<BoardTaskApi> {
  const { data } = await apiClient.post<BoardTaskApi>(`${boardPath(scope)}tasks/`, payload);
  return data;
}

export async function updateBoardTask(
  scope: TaskBoardScope,
  taskId: number,
  payload: BoardTaskUpdatePayload
): Promise<BoardTaskApi> {
  const { data } = await apiClient.patch<BoardTaskApi>(`${boardPath(scope)}tasks/${id(taskId)}/`, payload);
  return data;
}

export async function deleteBoardTask(scope: TaskBoardScope, taskId: number): Promise<void> {
  await apiClient.delete(`${boardPath(scope)}tasks/${id(taskId)}/`);
}

// ─── Single task ──────────────────────────────────────────────────────────────

export async function fetchTask(taskId: number): Promise<TaskDetailApi> {
  const { data } = await apiClient.get<TaskDetailApi>(`/api/tasks/${id(taskId)}/`);
  return data;
}

export async function updateTask(taskId: number, payload: TaskWritePayload): Promise<TaskDetailApi> {
  const { data } = await apiClient.patch<TaskDetailApi>(`/api/tasks/${id(taskId)}/`, payload);
  return data;
}

export async function assignTask(taskId: number, userId: string): Promise<AssignmentTaskApi> {
  const { data } = await apiClient.post<AssignmentTaskApi>(`/api/tasks/${id(taskId)}/assign/`, {
    user_id: userId,
  });
  return data;
}

/** Removes the primary assignee. */
export async function unassignTask(taskId: number): Promise<AssignmentTaskApi> {
  const { data } = await apiClient.delete<AssignmentTaskApi>(`/api/tasks/${id(taskId)}/assign/`);
  return data;
}

// ─── Comments ─────────────────────────────────────────────────────────────────

export async function fetchTaskComments(taskId: number, kind?: TaskCommentKind): Promise<TaskCommentApi[]> {
  const { data } = await apiClient.get<TaskCommentApi[]>(`/api/tasks/${id(taskId)}/comments/`, {
    params: kind ? { kind } : undefined,
  });
  return data;
}

export async function createTaskComment(
  taskId: number,
  input: { body: string; kind: TaskCommentKind }
): Promise<TaskCommentApi> {
  const { data } = await apiClient.post<TaskCommentApi>(`/api/tasks/${id(taskId)}/comments/`, input);
  return data;
}

export async function deleteTaskComment(taskId: number, commentId: number): Promise<void> {
  await apiClient.delete(`/api/tasks/${id(taskId)}/comments/${id(commentId)}/`);
}

// ─── Resources ────────────────────────────────────────────────────────────────

export async function fetchTaskResources(taskId: number): Promise<TaskResourceApi[]> {
  const { data } = await apiClient.get<TaskResourceApi[]>(`/api/tasks/${id(taskId)}/resources/`);
  return data;
}

export async function createTaskResource(
  taskId: number,
  input: { title: string; url: string; notes?: string }
): Promise<TaskResourceApi> {
  const { data } = await apiClient.post<TaskResourceApi>(`/api/tasks/${id(taskId)}/resources/`, input);
  return data;
}

export async function deleteTaskResource(taskId: number, resourceId: number): Promise<void> {
  await apiClient.delete(`/api/tasks/${id(taskId)}/resources/${id(resourceId)}/`);
}

// ─── Progress updates ─────────────────────────────────────────────────────────

export async function fetchTaskUpdates(taskId: number): Promise<TaskProgressUpdateApi[]> {
  const { data } = await apiClient.get<TaskProgressUpdateApi[]>(`/api/tasks/${id(taskId)}/updates/`);
  return data;
}

export async function createTaskUpdate(taskId: number, input: ProgressUpdateInput): Promise<TaskProgressUpdateApi> {
  const form = multipart(
    {
      progress: input.progress,
      next_steps: input.next_steps,
      percent_complete: input.percent_complete,
    },
    input.files
  );
  const { data } = await apiClient.post<TaskProgressUpdateApi>(`/api/tasks/${id(taskId)}/updates/`, form);
  return data;
}

export async function deleteTaskUpdate(taskId: number, updateId: number): Promise<void> {
  await apiClient.delete(`/api/tasks/${id(taskId)}/updates/${id(updateId)}/`);
}

/** The path is built from ids, not taken from the response's download_url. */
export function downloadTaskUpdateFile(taskId: number, updateId: number, file: { id: number; name: string }) {
  return downloadFile(`/api/tasks/${id(taskId)}/updates/${id(updateId)}/files/${id(file.id)}/`, file.name);
}

// ─── Submission / review ──────────────────────────────────────────────────────

export async function fetchTaskSubmission(taskId: number): Promise<SubmissionStateApi> {
  const { data } = await apiClient.get<SubmissionStateApi>(`/api/tasks/${id(taskId)}/submission/`);
  return data;
}

function submissionForm(input: Partial<SubmissionInput>): FormData {
  return multipart(
    {
      deliverable_url: input.deliverable_url,
      note: input.note,
      deliverable_title: input.deliverable_title,
      deliverable_kind: input.deliverable_kind,
    },
    input.files
  );
}

export async function submitTaskSubmission(taskId: number, input: SubmissionInput): Promise<SubmissionStateApi> {
  const { data } = await apiClient.post<SubmissionStateApi>(
    `/api/tasks/${id(taskId)}/submission/`,
    submissionForm(input)
  );
  return data;
}

export async function saveTaskSubmissionDraft(
  taskId: number,
  input: Partial<SubmissionInput>
): Promise<SubmissionVersionApi> {
  const { data } = await apiClient.put<SubmissionVersionApi>(
    `/api/tasks/${id(taskId)}/submission/draft/`,
    submissionForm(input)
  );
  return data;
}

export async function reviewTaskSubmission(taskId: number, input: ReviewInput): Promise<SubmissionStateApi> {
  const { data } = await apiClient.post<SubmissionStateApi>(`/api/tasks/${id(taskId)}/submission/review/`, input);
  return data;
}

export function downloadSubmissionFile(taskId: number, file: { id: number; name: string }) {
  return downloadFile(`/api/tasks/${id(taskId)}/submission/files/${id(file.id)}/`, file.name);
}

// ─── Ideas (Brainwriting) ─────────────────────────────────────────────────────

export async function fetchTaskIdeas(taskId: number): Promise<TaskIdeaApi[]> {
  const { data } = await apiClient.get<TaskIdeaApi[]>(`/api/tasks/${id(taskId)}/ideas/`);
  return data;
}

export async function createTaskIdea(taskId: number, body: string): Promise<TaskIdeaApi> {
  const { data } = await apiClient.post<TaskIdeaApi>(`/api/tasks/${id(taskId)}/ideas/`, { body });
  return data;
}

export async function deleteTaskIdea(taskId: number, ideaId: number): Promise<void> {
  await apiClient.delete(`/api/tasks/${id(taskId)}/ideas/${id(ideaId)}/`);
}

// ─── Report / lookups ─────────────────────────────────────────────────────────

export async function fetchTaskReport(query: TaskReportQuery = {}): Promise<TaskReportApi> {
  const params: Record<string, string | number> = {};
  if (query.scope) params.scope = query.scope;
  if (query.team_id !== undefined) params.team_id = id(query.team_id);
  const { data } = await apiClient.get<TaskReportApi>("/api/reports/tasks/", { params });
  return data;
}

export async function fetchTaskFormProjects(): Promise<TaskFormProjectApi[]> {
  const { data } = await apiClient.get<TaskFormProjectApi[]>("/api/projects/");
  return data;
}
