/**
 * V2 API layer — backend types, query keys, and fetch functions for V2 pages.
 * Uses apiClient (Axios instance with JWT auth).
 */

import { apiClient } from "./axios";
import type { BrainChatApi, BrainChatDetailApi } from "./api";

// ─── Backend response types ───────────────────────────────────────────────────

export type TeamApi = {
  id: number;
  name: string;
  description: string;
  lead: string;
  member_count: number;
  progress: number;
  completed_tasks: number;
  total_tasks: number;
  created_at: string;
};

export type TeamProjectApi = {
  id: number;
  name: string;
  active_tasks: number;
  closed_tasks: number;
  active_interns: number;
  progress: number;
};

export type TeamDetailApi = TeamApi & {
  blockers: number;
  active_interns: number;
  active_projects: number;
  projects: TeamProjectApi[];
};

export type InternApi = {
  id: string;
  name: string;
  designation: string;
  team: string;
  project: string;
  hours: number;
  specialization: string;
};

export type ProjectApi = {
  id: number;
  name: string;
  team: string;
  team_lead: string;
  interns: number;
  progress: number;
  status: string;
  target_date: string | null;
};

export type QuickPromptApi = {
  id: number;
  category: "writing" | "ideas" | "planning" | "summarize";
  title: string;
  description: string;
  prompt: string;
};

/** Stored values of projects.Project.status. */
export type ProjectStatusApi = "on_track" | "at_risk" | "completed";

/** Body of POST /api/projects/ (team leads only). */
export type CreateProjectPayload = {
  name: string;
  team_id: number;
  /** User UUID of the project manager. */
  team_lead_id: string | null;
  status: ProjectStatusApi;
  /** YYYY-MM-DD */
  target_date: string | null;
};

export type TaskBoardApi = {
  id: number;
  name: string;
  board_type: "personal" | "team";
};

export type AssignedTaskApi = {
  id: string;
  title: string;
  description: string;
  status: "active" | "pending" | "overdue" | "inactive" | "completed";
  priority: "high" | "medium" | "low";
  due_date: string | null;
  board: TaskBoardApi;
  created_by: string;
  assigned_to: { id: string; name: string } | null;
  created_at: string;
  updated_at: string;
};

export type RecentDocActivityApi = {
  id: number;
  title: string;
  type: "document" | "attachment";
  date: string;
};

export type DocumentApi = {
  id: number;
  title: string;
  is_favorite: boolean;
  updated_at: string;
};

export type AttachmentApi = {
  id: number;
  name: string;
  file_url: string | null;
  is_favorite: boolean;
  created_at: string;
};

// ─── Calendar API types ───────────────────────────────────────────────────────

export type CalendarEventType = "life" | "work";

export type CalendarEventApi = {
  id: number;
  title: string;
  event_type: CalendarEventType;
  date: string;
  start_time: string;
  end_time: string;
};

export type CalendarEventPayload = {
  title: string;
  event_type: CalendarEventType;
  date: string;
  start_time: string;
  end_time: string;
};

export type TodoApi = {
  id: number;
  title: string;
  completed: boolean;
};

export type TodoPayload = {
  title: string;
};

export type TodoUpdatePayload = {
  title?: string;
  completed?: boolean;
};

// ─── TanStack Query keys ──────────────────────────────────────────────────────

export const v2Keys = {
  teams: ["v2", "teams"] as const,
  team: (id: string | number) => ["v2", "teams", String(id)] as const,
  interns: ["v2", "interns"] as const,
  projects: ["v2", "projects"] as const,
  tasksAssignedToMe: ["v2", "tasks", "assigned-to-me"] as const,
  tasksCreatedByMe: ["v2", "tasks", "created-by-me"] as const,
  docsRecent: ["v2", "docs", "recent"] as const,
  docs: ["v2", "docs"] as const,
  attachments: ["v2", "docs", "attachments"] as const,
  calendarEvents: ["v2", "calendar", "events"] as const,
  todos: ["v2", "calendar", "todos"] as const,
  chats: ["v2", "chats"] as const,
  chat: (id: string | number) => ["v2", "chats", String(id)] as const,
  quickPrompts: ["v2", "brain", "prompts"] as const,
  profile: ["v2", "profile"] as const,
};

// ─── Teams API ────────────────────────────────────────────────────────────────

export async function fetchTeams(): Promise<TeamApi[]> {
  const r = await apiClient.get<TeamApi[]>("/api/teams/");
  return r.data;
}

export async function fetchTeam(
  id: string | number,
): Promise<TeamDetailApi> {
  const r = await apiClient.get<TeamDetailApi>(`/api/teams/${id}/`);
  return r.data;
}

// ─── Interns API ──────────────────────────────────────────────────────────────

export async function fetchInterns(): Promise<InternApi[]> {
  const r = await apiClient.get<InternApi[]>("/api/interns/");
  return r.data;
}

// ─── Projects API ─────────────────────────────────────────────────────────────

export async function fetchProjects(): Promise<ProjectApi[]> {
  const r = await apiClient.get<ProjectApi[]>("/api/projects/");
  return r.data;
}

export async function createProject(
  payload: CreateProjectPayload,
): Promise<ProjectApi> {
  const r = await apiClient.post<ProjectApi>("/api/projects/", payload);
  return r.data;
}

// ─── Tasks API ────────────────────────────────────────────────────────────────

export async function fetchTasksAssignedToMe(): Promise<AssignedTaskApi[]> {
  const r = await apiClient.get<AssignedTaskApi[]>(
    "/api/tasks/assigned-to-me/",
  );
  return r.data;
}

export async function fetchTasksCreatedByMe(): Promise<AssignedTaskApi[]> {
  const r = await apiClient.get<AssignedTaskApi[]>(
    "/api/tasks/created-by-me/",
  );
  return r.data;
}

// ─── Docs API ─────────────────────────────────────────────────────────────────

export async function fetchDocsRecent(): Promise<RecentDocActivityApi[]> {
  const r = await apiClient.get<RecentDocActivityApi[]>("/api/docs/recent/");
  return r.data;
}

export async function fetchDocs(): Promise<DocumentApi[]> {
  const r = await apiClient.get<DocumentApi[]>("/api/docs/");
  return r.data;
}

export async function fetchAttachments(): Promise<AttachmentApi[]> {
  const r = await apiClient.get<AttachmentApi[]>("/api/docs/attachments/");
  return r.data;
}

// ─── Calendar Events API ──────────────────────────────────────────────────────

/**
 * GET /api/calendar/events/
 *
 * Optional filters:
 * month: YYYY-MM
 * eventType: "life" | "work"
 */
export async function fetchCalendarEvents(
  month?: string,
  eventType?: CalendarEventType,
): Promise<CalendarEventApi[]> {
  const r = await apiClient.get<CalendarEventApi[]>(
    "/api/calendar/events/",
    {
      params: {
        ...(month ? { month } : {}),
        ...(eventType ? { event_type: eventType } : {}),
      },
    },
  );

  return r.data;
}

/** POST /api/calendar/events/ */
export async function createCalendarEvent(
  payload: CalendarEventPayload,
): Promise<CalendarEventApi> {
  const r = await apiClient.post<CalendarEventApi>(
    "/api/calendar/events/",
    payload,
  );

  return r.data;
}

/** PATCH /api/calendar/events/{id}/ */
export async function updateCalendarEvent(
  id: number,
  payload: Partial<CalendarEventPayload>,
): Promise<CalendarEventApi> {
  const r = await apiClient.patch<CalendarEventApi>(
    `/api/calendar/events/${id}/`,
    payload,
  );

  return r.data;
}

/** DELETE /api/calendar/events/{id}/ */
export async function deleteCalendarEvent(id: number): Promise<void> {
  await apiClient.delete(`/api/calendar/events/${id}/`);
}

// ─── Calendar To-Do API ───────────────────────────────────────────────────────

/** GET /api/calendar/todos/ */
export async function fetchTodos(): Promise<TodoApi[]> {
  const r = await apiClient.get<TodoApi[]>("/api/calendar/todos/");
  return r.data;
}

/** POST /api/calendar/todos/ */
export async function createTodo(
  payload: TodoPayload,
): Promise<TodoApi> {
  const r = await apiClient.post<TodoApi>(
    "/api/calendar/todos/",
    payload,
  );

  return r.data;
}

/** PATCH /api/calendar/todos/{id}/ */
export async function updateTodo(
  id: number,
  payload: TodoUpdatePayload,
): Promise<TodoApi> {
  const r = await apiClient.patch<TodoApi>(
    `/api/calendar/todos/${id}/`,
    payload,
  );

  return r.data;
}

/** DELETE /api/calendar/todos/{id}/ */
export async function deleteTodo(id: number): Promise<void> {
  await apiClient.delete(`/api/calendar/todos/${id}/`);
}

// ─── Helper: format ISO date string → "Dec 15, 2026" ─────────────────────────

export function formatIsoDate(isoDate: string | null): string {
  if (!isoDate) return "—";

  const d = new Date(isoDate.replace(/-/g, "/"));
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

// ─── AI chat and Quick Prompts ────────────────────────────────────────────────

/** GET /api/brain/prompts/ */
export async function fetchQuickPrompts(): Promise<QuickPromptApi[]> {
  const r = await apiClient.get<QuickPromptApi[]>("/api/brain/prompts/");
  return r.data;
}

// ─── AI chat (same saved-chat API as the V1 /brain page) ──────────────────────

export async function fetchChats(): Promise<BrainChatApi[]> {
  const r = await apiClient.get<BrainChatApi[]>("/api/brain/chats/");
  return r.data;
}

export async function fetchChat(id: string | number): Promise<BrainChatDetailApi> {
  const r = await apiClient.get<BrainChatDetailApi>(`/api/brain/chats/${id}/`);
  return r.data;
}

export async function createChat(title: string): Promise<BrainChatDetailApi> {
  const r = await apiClient.post<BrainChatDetailApi>("/api/brain/chats/", { title });
  return r.data;
}

export async function sendChatMessage(
  id: string | number,
  text: string
): Promise<BrainChatDetailApi> {
  const r = await apiClient.post<BrainChatDetailApi>(`/api/brain/chats/${id}/send/`, {
    text,
    image: "",
  });
  return r.data;
}

export type MessageFeedbackPayload = {
  rating: "up" | "down";
  comment?: string;
};

export type MessageFeedbackApi = {
  message: string;
  message_id: number;
  feedback: {
    id: number;
    rating: "up" | "down";
    comment: string;
    created_at: string;
    updated_at: string;
  };
  created: boolean;
};

export async function submitMessageFeedback(
  messageId: number,
  payload: MessageFeedbackPayload,
): Promise<MessageFeedbackApi> {
  const r = await apiClient.post<MessageFeedbackApi>(
    `/api/brain/messages/${messageId}/feedback/`,
    payload,
  );
  return r.data;
}

export async function fetchProfileName(): Promise<{ fullName: string }> {
  const r = await apiClient.get<{ fullName: string }>("/api/profile/");
  return r.data;
}