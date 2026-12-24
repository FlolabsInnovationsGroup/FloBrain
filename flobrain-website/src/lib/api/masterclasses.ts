/**
 * Masterclasses (mirrored from Notion). Ids are Notion page ids (strings).
 *
 *   GET   /api/masterclasses/?search=&page=&page_size=   {results, pagination}
 *   GET   /api/masterclasses/assigned-to-me/             {count, results}
 *   GET   /api/masterclasses/{id}/
 *   POST  /api/masterclasses/{id}/assign/   leads/admins: {user_ids, due_date?}
 *   PATCH /api/masterclasses/{id}/progress/ {status, progress}
 *
 * Status values are "not_started" | "in_progress" | "completed". The backend
 * pins progress to 0 for not_started and 100 for completed, and rejects 100
 * while in_progress.
 */

import { apiClient } from "../axios";
import type { Paginated } from "./common";

export type MasterclassStatus = "not_started" | "in_progress" | "completed";

export const MASTERCLASS_STATUSES: { value: MasterclassStatus; label: string }[] = [
  { value: "not_started", label: "Not started" },
  { value: "in_progress", label: "In progress" },
  { value: "completed", label: "Completed" },
];

export type MasterclassApi = {
  notion_id: string;
  name: string;
  url: string;
};

export type MasterclassAssignmentApi = {
  /** null for masterclasses linked to the user's team without an explicit assignment. */
  id: number | null;
  masterclass: MasterclassApi;
  assigned_by_name: string | null;
  due_date: string | null;
  status: MasterclassStatus;
  progress: number;
  completed_at: string | null;
  assignment_source?: "explicit" | "notion_team";
};

export type AssignedMasterclassesApi = {
  count: number;
  results: MasterclassAssignmentApi[];
};

export type AssignMasterclassPayload = {
  user_ids: string[];
  /** YYYY-MM-DD */
  due_date?: string | null;
};

export type AssignMasterclassResultApi = {
  created: number;
  updated: number;
  assignments: MasterclassAssignmentApi[];
};

export type MasterclassQuery = { search?: string; page?: number; page_size?: number };

export const MAX_ASSIGNEES = 100;

export const masterclassKeys = {
  all: ["masterclasses"] as const,
  list: (query: MasterclassQuery) => ["masterclasses", "list", query] as const,
  assigned: ["masterclasses", "assigned-to-me"] as const,
  detail: (id: string) => ["masterclasses", "detail", id] as const,
};

const path = (id: string, suffix = "") => `/api/masterclasses/${encodeURIComponent(id)}/${suffix}`;

/**
 * Statuses used to be stored as "not started" / "in progress" (with spaces).
 * Map any spelling onto the current wire values so a row written before the
 * rename, or served by a backend that has not migrated yet, still renders.
 */
export function normalizeStatus(value: string | null | undefined): MasterclassStatus {
  const normalized = (value ?? "").trim().toLowerCase().replace(/[\s-]+/g, "_");
  return normalized === "in_progress" || normalized === "completed" ? normalized : "not_started";
}

function normalizeAssignment(item: MasterclassAssignmentApi): MasterclassAssignmentApi {
  return { ...item, status: normalizeStatus(item.status) };
}

export async function fetchMasterclasses(query: MasterclassQuery = {}): Promise<Paginated<MasterclassApi>> {
  const params: Record<string, string | number> = {};
  const search = query.search?.trim();
  if (search) params.search = search.slice(0, 100);
  if (query.page) params.page = query.page;
  if (query.page_size) params.page_size = query.page_size;
  const { data } = await apiClient.get<Paginated<MasterclassApi>>("/api/masterclasses/", { params });
  return data;
}

export async function fetchAssignedMasterclasses(): Promise<AssignedMasterclassesApi> {
  const { data } = await apiClient.get<AssignedMasterclassesApi>("/api/masterclasses/assigned-to-me/");
  return { ...data, results: (data.results ?? []).map(normalizeAssignment) };
}

export async function fetchMasterclass(id: string): Promise<MasterclassApi> {
  const { data } = await apiClient.get<MasterclassApi>(path(id));
  return data;
}

export async function assignMasterclass(
  id: string,
  payload: AssignMasterclassPayload
): Promise<AssignMasterclassResultApi> {
  const user_ids = Array.from(new Set(payload.user_ids));
  if (user_ids.length === 0) throw new Error("Pick at least one person.");
  if (user_ids.length > MAX_ASSIGNEES) throw new Error(`You can assign at most ${MAX_ASSIGNEES} people at once.`);
  const body: AssignMasterclassPayload = { user_ids };
  if (payload.due_date) body.due_date = payload.due_date;
  const { data } = await apiClient.post<AssignMasterclassResultApi>(path(id, "assign/"), body);
  return { ...data, assignments: (data.assignments ?? []).map(normalizeAssignment) };
}

/** Keeps status and progress consistent the way the backend requires. */
export function normalizeProgress(status: MasterclassStatus, progress: number): { status: MasterclassStatus; progress: number } {
  const clamped = Math.min(100, Math.max(0, Math.round(Number.isFinite(progress) ? progress : 0)));
  if (status === "completed") return { status, progress: 100 };
  if (status === "not_started") return { status, progress: 0 };
  // 100% is what "completed" is for; the backend rejects it while in progress.
  return { status, progress: Math.min(99, clamped) };
}

export async function updateMasterclassProgress(
  id: string,
  status: MasterclassStatus,
  progress: number
): Promise<MasterclassAssignmentApi> {
  const { data } = await apiClient.patch<MasterclassAssignmentApi>(
    path(id, "progress/"),
    normalizeProgress(status, progress)
  );
  return normalizeAssignment(data);
}

/** Only http(s) links are rendered as anchors. */
export function safeHttpUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}
