/**
 * Types, query key and fetcher for GET /api/me/intern-dashboard/
 * (backend: leadership/views.py InternDashboardView).
 *
 * Kept next to InternDashboardScreen rather than in src/lib/v2-api.ts so the
 * dashboard wiring stays self-contained; move it into v2-api.ts if another
 * screen starts reading this endpoint.
 */

import { apiClient } from "@/lib/axios";

export type InternDashboardSourceSplit = {
  total: number;
  sources: { flobrain: number; notion: number };
};

/**
 * One open task. FloBrain tasks have numeric ids; Notion tasks use the string
 * "notion:<uuid>", so ids are only unique as strings.
 */
export type InternDashboardTaskApi = {
  id: number | string;
  source: "flobrain" | "notion";
  title: string;
  status: "todo" | "in_progress" | "in_review" | "blocked" | "done";
  priority: string | null;
  due_date: string | null;
  project: string | null;
  /** Absent on Notion items. */
  team?: string | null;
  url: string | null;
  blocked: boolean;
  created_at: string | null;
  notion_status?: string;
};

export type InternDashboardDeadlineApi = {
  title: string;
  /** YYYY-MM-DD */
  date: string;
  source: "flobrain" | "notion";
  kind: "task" | "project";
  overdue: boolean;
};

export type InternDashboardTeamApi = {
  id: number;
  name: string;
  my_role: string;
  /** Username or email of the team lead; "" when the team has none. */
  lead: string;
  member_count: number;
};

export type InternDashboardLearningApi = {
  masterclasses_assigned: number;
  masterclasses_not_started: number;
  masterclasses_completed: number;
  masterclasses_in_progress: number;
  /**
   * 0..100. Average progress over every assigned masterclass; team-linked
   * masterclasses the intern has not started yet count as 0%.
   */
  masterclasses_progress: number;
  onboarding_status: string | null;
};

export type InternDashboardApi = {
  hours: {
    completed: number;
    target: number;
    percent: number;
    sources: { flobrain: number; notion: number };
  };
  /** Same value as learning.masterclasses_assigned. */
  masterclasses_assigned: number;
  tasks_this_week: InternDashboardSourceSplit;
  tasks_in_progress: InternDashboardSourceSplit;
  my_tasks: InternDashboardTaskApi[];
  deadlines: InternDashboardDeadlineApi[];
  blockers: InternDashboardTaskApi[];
  teams: InternDashboardTeamApi[];
  learning: InternDashboardLearningApi;
  todos: { id: number; title: string; completed: boolean }[];
  my_time: {
    today_seconds: number;
    running: { id: number; started_at: string; task: string | null } | null;
  };
  notion: { enabled: boolean; last_synced_at: string | null };
};

/**
 * Query key for the intern dashboard. Anything that changes masterclass
 * progress (e.g. PATCH /api/masterclasses/{id}/progress/) should invalidate
 * this key so the learning card refreshes.
 */
export const internDashboardKey = ["v2", "me", "intern-dashboard"] as const;

export async function fetchInternDashboard(): Promise<InternDashboardApi> {
  const r = await apiClient.get<InternDashboardApi>("/api/me/intern-dashboard/");
  return r.data;
}
