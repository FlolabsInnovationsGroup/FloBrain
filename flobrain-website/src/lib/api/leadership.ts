/**
 * Leadership + intern dashboards, intern list and the activity log.
 *
 * GET /api/leadership/summary/?team_id=   (403 if the caller leads no team)
 * GET /api/me/intern-dashboard/
 * GET /api/interns/
 * GET /api/activity/?from=&to=&user_id=&team_id=&project_id=&type=&page=&page_size=
 *
 * Numbers that mix FloBrain and the Notion mirror carry a `sources` breakdown;
 * list items carry `source: "flobrain" | "notion"`.
 */

import { apiClient } from "../axios";
import type { Paginated } from "./common";

export type DataSource = "flobrain" | "notion";

export type SourcedCount = {
  total: number;
  sources: { flobrain: number; notion: number };
};

export type NotionIntegrationApi = {
  enabled: boolean;
  last_synced_at: string | null;
};

export type TeamHealthApi = "on_track" | "at_risk" | "blocked";

export type SummaryTeamApi = {
  id: number;
  name: string;
  lead: string;
  members: number;
  progress: number;
  status: TeamHealthApi;
  status_label: string;
};

export type SummaryInternApi = {
  id: string;
  name: string;
  team: string;
  team_id: number;
  tasks: number;
  hours: number;
  progress: number;
  status: "Active" | "Away";
};

/** Task item used by both dashboards (FloBrain task or Notion mirror task). */
export type DashboardTaskApi = {
  /** Integer for FloBrain tasks, "notion:<id>" for Notion tasks. */
  id: number | string;
  source: DataSource;
  title: string;
  status: string;
  notion_status?: string;
  priority: string | null;
  due_date: string | null;
  project: string | null;
  team?: string | null;
  url: string | null;
  blocked: boolean;
  created_at: string | null;
};

export type SummaryMilestoneApi = {
  /** Project id, or "milestone-<id>" for project milestones. */
  id: number | string;
  project_name: string;
  milestone?: string;
  type: "Deadline" | "Milestone";
  team: string;
  target_date: string;
  status: string;
  overdue: boolean;
};

export type LeadershipSummaryApi = {
  teams: SummaryTeamApi[];
  interns: SummaryInternApi[];
  scope: {
    teams: { id: number; name: string; notion_linked: boolean }[];
    week: { start_date: string; end_date: string; timezone: string; week_start_day: string };
  };
  total_interns: SourcedCount;
  active_projects: number;
  tasks_completed_this_week: SourcedCount;
  pending_tasks: SourcedCount;
  project_blockers: SourcedCount;
  new_tasks: DashboardTaskApi[];
  milestones: SummaryMilestoneApi[];
  notion: NotionIntegrationApi;
};

export type InternDeadlineApi = {
  title: string;
  date: string;
  source: DataSource;
  kind: "task" | "project";
  overdue: boolean;
};

export type InternDashboardApi = {
  hours: {
    completed: number;
    target: number;
    percent: number;
    sources: { flobrain: number; notion: number };
  };
  masterclasses_assigned: number;
  tasks_this_week: SourcedCount;
  tasks_in_progress: SourcedCount;
  my_tasks: DashboardTaskApi[];
  deadlines: InternDeadlineApi[];
  blockers: DashboardTaskApi[];
  teams: { id: number; name: string; my_role: string; lead: string; member_count: number }[];
  learning: {
    masterclasses_assigned: number;
    masterclasses_not_started: number;
    masterclasses_completed: number;
    masterclasses_in_progress: number;
    masterclasses_progress: number;
    onboarding_status: string | null;
  };
  todos: { id: number; title: string; completed: boolean }[];
  my_time: {
    today_seconds: number;
    running: { id: number; started_at: string; task: string | null } | null;
  };
  notion: NotionIntegrationApi;
};

/** One row per intern team membership (an intern in two teams has two rows). */
export type InternRowApi = {
  id: string;
  name: string;
  designation: string;
  team: string;
  team_id: number;
  project: string;
  project_id: number | null;
  hours: number;
  specialization: string;
  open_tasks: number;
  notion_hours_total: number;
  row_key: string;
  weekly_target_hours: number;
  progress: number;
  status: "Active" | "Away";
};

export type ActivityTypeApi =
  | "task_created"
  | "task_updated"
  | "task_status_changed"
  | "task_completed"
  | "task_assigned"
  | "comment_added"
  | "progress_update"
  | "time_logged"
  | "doc_created"
  | "file_uploaded"
  | "masterclass_assigned"
  | "masterclass_completed";

/** Labels of activity.models.ActivityLog.TYPE_CHOICES. */
export const ACTIVITY_TYPE_LABELS: Record<ActivityTypeApi, string> = {
  task_created: "Task created",
  task_updated: "Task updated",
  task_status_changed: "Task status changed",
  task_completed: "Task completed",
  task_assigned: "Task assigned",
  comment_added: "Comment added",
  progress_update: "Progress update",
  time_logged: "Time logged",
  doc_created: "Document created",
  file_uploaded: "File uploaded",
  masterclass_assigned: "Masterclass assigned",
  masterclass_completed: "Masterclass completed",
};

export type ActivityLogApi = {
  id: number;
  date: string;
  user: { id: string | null; name: string };
  role: string;
  team: { id: number; name: string } | null;
  project: { id: number; name: string } | null;
  activity_type: ActivityTypeApi;
  activity_label: string;
  details: string;
  target: { type: string; id: string } | null;
  start_time: string | null;
  end_time: string | null;
  start_clock: string | null;
  end_clock: string | null;
  minutes: number | null;
  created_at: string;
};

export type ActivityPageApi = Paginated<ActivityLogApi> & {
  summary: { total: number; today: number; active_users: number };
};

export type ActivityQuery = {
  from?: string;
  to?: string;
  user_id?: string;
  team_id?: number;
  project_id?: number;
  type?: ActivityTypeApi;
  page?: number;
  page_size?: number;
};

export const leadershipKeys = {
  all: ["leadership"] as const,
  summary: (teamId?: number) => ["leadership", "summary", teamId ?? "all"] as const,
  internDashboard: ["leadership", "intern-dashboard"] as const,
  interns: ["leadership", "interns"] as const,
  activity: (query: ActivityQuery) => ["leadership", "activity", query] as const,
};

export async function fetchLeadershipSummary(teamId?: number): Promise<LeadershipSummaryApi> {
  const params = teamId !== undefined ? { team_id: teamId } : undefined;
  const { data } = await apiClient.get<LeadershipSummaryApi>("/api/leadership/summary/", { params });
  return data;
}

export async function fetchInternDashboard(): Promise<InternDashboardApi> {
  const { data } = await apiClient.get<InternDashboardApi>("/api/me/intern-dashboard/");
  return data;
}

export async function fetchInternRows(): Promise<InternRowApi[]> {
  const { data } = await apiClient.get<InternRowApi[]>("/api/interns/");
  return data;
}

export async function fetchActivity(query: ActivityQuery = {}): Promise<ActivityPageApi> {
  const params: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== "") params[key] = value as string | number;
  }
  const { data } = await apiClient.get<ActivityPageApi>("/api/activity/", { params });
  return data;
}
