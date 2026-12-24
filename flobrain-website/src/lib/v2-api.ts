/**
 * V2 API layer — backend types, query keys, and fetch functions for V2 pages.
 * Uses apiClient (Axios instance with JWT auth).
 */

import { apiClient } from "./axios";
import type { BrainChatApi, BrainChatDetailApi } from "./api";
import type { AssignmentTaskApi } from "./api/tasks";

// Teams and projects live in lib/api/; re-exported so existing imports keep working.
export {
  fetchTeams,
  fetchTeam,
  type TeamApi,
  type TeamDetailApi,
  type TeamMemberApi,
  type TeamProjectApi,
} from "./api/teams";
export {
  fetchProjects,
  createProject,
  type CreateProjectPayload,
  type ProjectApi,
  type ProjectStatusApi,
} from "./api/projects";

// ─── Backend response types ───────────────────────────────────────────────────

export type InternApi = {
  id: string;
  name: string;
  designation: string;
  team: string;
  project: string;
  hours: number;
  specialization: string;
};

export type QuickPromptApi = {
  id: number;
  category: "writing" | "ideas" | "planning" | "summarize";
  title: string;
  description: string;
  prompt: string;
};

export type TaskBoardApi = AssignmentTaskApi["board"];

/**
 * Rows of /api/tasks/assigned-to-me/ and /created-by-me/ (full type in lib/api/tasks.ts).
 * `status` is the stored value (todo, in_progress, done, ...); use `ui_status` for the
 * V2 vocabulary (active, pending, overdue, inactive, completed).
 */
export type AssignedTaskApi = AssignmentTaskApi;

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
// Calendar, meeting and to-do types and functions live in ./api/calendar.ts;
// they are re-exported here so existing imports keep working.

export type {
  CalendarEventType,
  CalendarEventApi,
  CalendarEventPayload,
  TodoApi,
  TodoPayload,
  TodoUpdatePayload,
} from "./api/calendar";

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

// ─── Interns API ──────────────────────────────────────────────────────────────

export async function fetchInterns(): Promise<InternApi[]> {
  const r = await apiClient.get<InternApi[]>("/api/interns/");
  return r.data;
}

// ─── Tasks API ────────────────────────────────────────────────────────────────

export async function fetchTasksAssignedToMe(): Promise<AssignedTaskApi[]> {
  const r = await apiClient.get<AssignedTaskApi[]>("/api/tasks/assigned-to-me/");
  return r.data;
}

export async function fetchTasksCreatedByMe(): Promise<AssignedTaskApi[]> {
  const r = await apiClient.get<AssignedTaskApi[]>("/api/tasks/created-by-me/");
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

// ─── Calendar Events + To-Do API (see ./api/calendar.ts) ──────────────────────

export {
  fetchCalendarEvents,
  createCalendarEvent,
  updateCalendarEvent,
  deleteCalendarEvent,
  fetchTodos,
  createTodo,
  updateTodo,
  deleteTodo,
} from "./api/calendar";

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

export async function renameAiChat(
  id: string | number,
  title: string
): Promise<BrainChatDetailApi> {
  const r = await apiClient.patch<BrainChatDetailApi>(`/api/brain/chats/${id}/`, { title });
  return r.data;
}

export async function deleteAiChat(id: string | number): Promise<void> {
  await apiClient.delete(`/api/brain/chats/${id}/`);
}

export async function sendChatMessage(
  id: string | number,
  text: string,
  model?: string
): Promise<BrainChatDetailApi> {
  const payload: { text: string; image: string; model?: string } = {
    text,
    image: "",
  };
  if (model && model !== "auto") payload.model = model;

  const r = await apiClient.post<BrainChatDetailApi>(`/api/brain/chats/${id}/send/`, {
    ...payload,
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
  payload: MessageFeedbackPayload
): Promise<MessageFeedbackApi> {
  const r = await apiClient.post<MessageFeedbackApi>(
    `/api/brain/messages/${messageId}/feedback/`,
    payload
  );
  return r.data;
}

export async function fetchProfileName(): Promise<{ fullName: string }> {
  const r = await apiClient.get<{ fullName: string }>("/api/profile/");
  return r.data;
}
