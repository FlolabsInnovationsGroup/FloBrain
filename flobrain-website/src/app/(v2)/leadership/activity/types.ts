/** Activity types shown in the log. Illustrative until the backend defines its own set. */
export const ACTIVITY_TYPES = [
  "Created Project",
  "Updated Project",
  "Created Task",
  "Updated Task",
  "Completed Task",
  "Joined Meeting",
  "Logged Time",
  "Created Team",
  "Updated Team",
] as const;

export type ActivityType = (typeof ACTIVITY_TYPES)[number];

export type ActivityUserRole = "Intern" | "Team Lead" | "Manager";

/**
 * Response shape expected from the future `GET /api/activity/` endpoint
 * (snake_case, ISO timestamps). Mock data uses this shape so the swap is a
 * one-line change in `api.ts`.
 */
export type ActivityLogApi = {
  id: string;
  user_id: string;
  user_name: string;
  user_role: ActivityUserRole;
  activity_type: ActivityType;
  description: string;
  project_id: string | null;
  project_name: string | null;
  team_id: string | null;
  team_name: string | null;
  started_at: string;
  /** Null for instant activities with no tracked end. */
  ended_at: string | null;
  /** Null lets the client compute it from `started_at` / `ended_at`. */
  duration_minutes: number | null;
  created_at: string;
};

/** Activity record used by the UI. */
export type ActivityLog = {
  id: string;
  userId: string;
  userName: string;
  userRole: ActivityUserRole;
  activityType: ActivityType;
  description: string;
  projectId: string | null;
  projectName: string | null;
  teamId: string | null;
  teamName: string | null;
  startedAt: Date;
  endedAt: Date | null;
  /** Null when there is no end time to measure against. */
  durationMinutes: number | null;
  createdAt: Date;
};

/** Empty string means "All" for that filter. */
export type ActivityFilterState = {
  userId: string;
  activityType: ActivityType | "";
  projectId: string;
  teamId: string;
};

export type ActivityFilterOption = {
  value: string;
  label: string;
};

export type ActivityFilterOptions = {
  users: ActivityFilterOption[];
  activityTypes: ActivityFilterOption[];
  projects: ActivityFilterOption[];
  teams: ActivityFilterOption[];
};

export type ActivitySummary = {
  totalActivities: number;
  todaysActivities: number;
  usersActiveToday: number;
};

/** A page number, or a gap in the page list. */
export type PaginationItem = number | "ellipsis";
