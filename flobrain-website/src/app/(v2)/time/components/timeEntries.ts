
import { apiClient } from "@/lib/axios";

export type TimeEntry = {
  id: number;
  task_id: number | null;
  task_title: string | null;
  task_label?: string | null;
  title?: string | null;
  description?: string | null;
  board_id: number | null;
  board_name: string | null;
  project_id: number | null;
  project_name: string | null;
  room_id?: number | null;
  room_name?: string | null;
  source?: string | null;
  started_at: string;
  stopped_at: string | null;
  duration_seconds: number | null;
  elapsed_seconds?: number | null;
  paused_at?: string | null;
  paused_seconds?: number;
  is_running: boolean;
  is_paused?: boolean;
  state?: "running" | "paused" | "stopped";
  kimai_sync?: boolean;
};

export const TIMER_REFERENCE_DATE = new Date(2026, 9, 26);

export const HISTORY_REFERENCE_DATE = new Date();

export function formatDate(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function formatHoursMinutes(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return `${hours}h ${minutes}m`;
}

export function clockTime(iso: string) {
  return iso.slice(11, 19);
}

export function groupByDate(entries: TimeEntry[]) {
  const grouped: Record<string, TimeEntry[]> = {};

  for (const entry of entries) {
    const key = entry.started_at.slice(0, 10);
    (grouped[key] ??= []).push(entry);
  }

  for (const list of Object.values(grouped)) {
    list.sort((a, b) => a.started_at.localeCompare(b.started_at));
  }

  return grouped;
}

export function sumSeconds(list: TimeEntry[]) {
  return list.reduce(
    (total, entry) => total + (entry.duration_seconds ?? 0),
    0
  );
}

export async function fetchEntries(
  from: string,
  to: string
): Promise<TimeEntry[]> {
  const allEntries: TimeEntry[] = [];
  const limit = 500;
  let offset = 0;

  while (true) {
    const response = await apiClient.get<TimeEntry[]>("/api/time/entries/", {
      params: { from, to, limit, offset },
    });

    const page = response.data;
    allEntries.push(...page);

    if (page.length < limit) break;

    offset += limit;
  }

  return allEntries;
}

export function addDays(date: Date, days: number) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

export function formatClock(totalSeconds: number) {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const h = String(Math.floor(safe / 3600)).padStart(2, "0");
  const m = String(Math.floor((safe % 3600) / 60)).padStart(2, "0");
  const s = String(safe % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

export function formatCompact(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);

  if (hours && minutes) return `${hours}h ${minutes}m`;
  if (hours) return `${hours}h`;
  return `${minutes}m`;
}

/**
 * Backend current-session endpoint.
 * Returns the active or paused session, or null.
 */
export async function fetchCurrentEntry(): Promise<TimeEntry | null> {
  const response = await apiClient.get<{
    entry: TimeEntry | null;
    server_time: string;
  }>("/api/time/current/");

  return response.data.entry;
}

/**
 * Compatibility helper for components that still use the old function name.
 */
export async function fetchRunningEntry(): Promise<TimeEntry | null> {
  return fetchCurrentEntry();
}

export type StartTimerInput = {
  task_id?: number;
  task_label?: string;
  description?: string;
  room_id?: number;
  project_id?: number;
};

export async function startTimer(input: StartTimerInput) {
  const response = await apiClient.post<TimeEntry>(
    "/api/time/start/",
    input
  );

  return response.data;
}

export async function stopTimer() {
  const response = await apiClient.post<TimeEntry>("/api/time/stop/");
  return response.data;
}

export async function pauseTimer() {
  const response = await apiClient.post<TimeEntry>("/api/time/pause/");
  return response.data;
}

export async function resumeTimer() {
  const response = await apiClient.post<TimeEntry>("/api/time/resume/");
  return response.data;
}

export type ManualTimeEntryInput = {
  task_id?: number;
  task_label?: string;
  description?: string;
  project_id?: number;
  room_id?: number;
  date: string;
  start: string;
  end: string;
};

export async function createManualEntry(input: ManualTimeEntryInput) {
  const response = await apiClient.post<TimeEntry>(
    "/api/time/entries/",
    input
  );

  return response.data;
}

export type UpdateTimeEntryInput = {
  task_id?: number | null;
  task_label?: string | null;
  description?: string | null;
  room_id?: number | null;
  project_id?: number | null;
  start_time?: string;
  end_time?: string;
};

export async function updateTimeEntry(
  entryId: number,
  input: UpdateTimeEntryInput
) {
  const response = await apiClient.patch<TimeEntry>(
    `/api/time/entries/${entryId}/`,
    input
  );

  return response.data;
}

export async function deleteTimeEntry(entryId: number) {
  await apiClient.delete(`/api/time/entries/${entryId}/`);
}

/** Event the shell fires when the already-active History tab is clicked. */
export const HISTORY_TAB_EVENT = "timer:history-tab";
