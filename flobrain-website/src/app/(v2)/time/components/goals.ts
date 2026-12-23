import { apiClient } from "@/lib/axios";

export type GoalStatus = "on_track" | "at_risk" | "completed";
export type GoalScope = "general" | "project" | "task";

/** One goal from /api/time/goals/. Progress is computed by the backend. */
export type TimerGoal = {
  id: string;
  title: string;
  scope: GoalScope;
  project_id: number | null;
  project_name: string | null;
  task_id: number | null;
  task_title: string | null;
  target_hours: number;
  start_date: string | null;
  end_date: string | null;
  note: string;
  created_at: string;
  tracked_hours: number;
  /** Not capped: 150 means half as much again as the target. */
  percent: number;
  status: GoalStatus;
  /** Human date line, e.g. "Deadline · Nov 1" or "This week". */
  date_label: string;
};

export type GoalPayload = {
  title: string;
  scope: GoalScope;
  project_id?: number;
  task_id?: number;
  target_hours: number;
  start_date: string;
  end_date: string;
  note: string;
};

/** Under ["v2", "time"], so stopping the timer refreshes the goals too. */
export const GOALS_KEY = ["v2", "time", "goals"] as const;

export const GOAL_STATUS_LABEL: Record<GoalStatus, string> = {
  on_track: "ON TRACK",
  at_risk: "AT RISK",
  completed: "COMPLETED",
};

export const goalHours = (hours: number) => `${Number(hours.toFixed(2))}h`;

/** Grey line under the title. */
export const goalLink = (goal: TimerGoal) => goal.project_name ?? goal.task_title ?? "All projects";

export async function fetchGoals(): Promise<TimerGoal[]> {
  const response = await apiClient.get<TimerGoal[]>("/api/time/goals/");
  return response.data;
}

export async function createGoal(payload: GoalPayload): Promise<TimerGoal> {
  const response = await apiClient.post<TimerGoal>("/api/time/goals/", payload);
  return response.data;
}

export async function updateGoal(id: string, payload: Partial<GoalPayload>): Promise<TimerGoal> {
  const response = await apiClient.patch<TimerGoal>(`/api/time/goals/${id}/`, payload);
  return response.data;
}

/** A goal that is already gone (404) counts as deleted. */
export async function deleteGoal(id: string): Promise<void> {
  await apiClient.delete(`/api/time/goals/${id}/`, {
    validateStatus: (status) => (status >= 200 && status < 300) || status === 404,
  });
}

/** The first message in an API error, e.g. {"end_date": ["..."]} or {"detail": "..."}. */
export function goalError(error: unknown, fallback: string): string {
  const response = (error as { response?: { status?: number; data?: unknown } })?.response;
  if (response?.status === 404) {
    return "That goal, project or task is no longer available to you.";
  }
  const data = response?.data;
  if (!data || typeof data !== "object") return fallback;
  const first: unknown = Object.values(data)[0];
  const message: unknown = Array.isArray(first) ? first[0] : first;
  return typeof message === "string" ? message : fallback;
}
