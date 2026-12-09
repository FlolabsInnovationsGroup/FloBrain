import { apiClient } from "@/lib/axios";

export type TimeEntry = {
  id: number;
  task_id: number;
  task_title: string;
  board_id: number;
  board_name: string;
  project_id: number | null;
  project_name: string | null;
  started_at: string;
  stopped_at: string | null;
  duration_seconds: number | null;
  is_running: boolean;
};

/**
 * Reference date used by the Figma Timer screens (Monday, Oct 26, 2026).
 * The designs show these exact dates, so the views are anchored here instead
 * of the system clock. Change this single value to make them follow "today".
 */
export const TIMER_REFERENCE_DATE = new Date(2026, 9, 26);

export function formatDate(date: Date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

// "2h 10m"
export function formatHoursMinutes(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return `${hours}h ${minutes}m`;
}

// The API's default REPORT_TIMEZONE is UTC, so daily grouping and the
// displayed clock times both use the UTC parts of the ISO timestamp.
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
  return list.reduce((total, entry) => total + (entry.duration_seconds ?? 0), 0);
}

export async function fetchEntries(from: string, to: string): Promise<TimeEntry[]> {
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

/** History screens show "Thursday November 27, 2026" as today (Figma reference). */
export const HISTORY_REFERENCE_DATE = new Date(2026, 10, 27);

export function addDays(date: Date, days: number) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}

// "01:40:10"
export function formatClock(totalSeconds: number) {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const h = String(Math.floor(safe / 3600)).padStart(2, "0");
  const m = String(Math.floor((safe % 3600) / 60)).padStart(2, "0");
  const s = String(safe % 60).padStart(2, "0");
  return `${h}:${m}:${s}`;
}

// "2h 15m", "45m", "3h"
export function formatCompact(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (hours && minutes) return `${hours}h ${minutes}m`;
  if (hours) return `${hours}h`;
  return `${minutes}m`;
}

export async function fetchRunningEntry(): Promise<TimeEntry | null> {
  const response = await apiClient.get<TimeEntry[]>("/api/time/entries/", {
    params: { limit: 20 },
  });
  return response.data.find((entry) => entry.is_running) ?? null;
}

export async function startTimer(taskId: number, projectId?: number | null) {
  const response = await apiClient.post<TimeEntry>("/api/time/start/", {
    task_id: taskId,
    ...(projectId ? { project_id: projectId } : {}),
  });
  return response.data;
}

export async function stopTimer() {
  const response = await apiClient.post<TimeEntry>("/api/time/stop/");
  return response.data;
}

/** Event the shell fires when the already-active History tab is clicked. */
export const HISTORY_TAB_EVENT = "timer:history-tab";
