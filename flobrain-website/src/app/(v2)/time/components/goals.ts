/**
 * Goal shape used by the Goals Overview. The backend has no goals API yet, so nothing in the
 * production code creates goals; this type only describes what the screen can render.
 */
export type GoalStatus = "on-track" | "at-risk" | "completed";

export type TimerGoal = {
  id: string;
  title: string;
  /** Grey line under the title (project or area). */
  scope: string;
  status: GoalStatus;
  trackedHours: number;
  targetHours: number;
  /** Bottom-left line, e.g. "Deadline · Nov 1" or "Completed · Oct 24". */
  dateLabel: string;
  /** Bottom-right line, e.g. "Weekly target". */
  note: string;
};

export const GOAL_STATUS_LABEL: Record<GoalStatus, string> = {
  "on-track": "ON TRACK",
  "at-risk": "AT RISK",
  completed: "COMPLETED",
};

export const goalProgress = (goal: TimerGoal) =>
  goal.targetHours > 0 ? Math.min(100, Math.round((goal.trackedHours / goal.targetHours) * 100)) : 0;

export const goalHours = (hours: number) => `${Number(hours.toFixed(1))}h`;
