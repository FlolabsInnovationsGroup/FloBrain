export type ProjectStatus = "On Track" | "At Risk" | "Completed";

export interface Project {
  id: string;
  name: string;
  teamLead: string;
  team: string;
  interns: number;
  progress: number;
  status: ProjectStatus;
  targetDate: string;
}

export type ProjectGoal = {
  id: string;
  label: string;
  done: boolean;
};

export type ProjectMilestone = {
  id: string;
  label: string;
  /** Completion of this milestone, 0–100. */
  progress: number;
  /** YYYY-MM-DD or "" */
  targetDate?: string;
};

export type ProjectTimelineState = "done" | "current" | "upcoming";

export type ProjectTimelineStage = {
  id: string;
  label: string;
  date: string;
  state: ProjectTimelineState;
};

export type ProjectDetail = Project & {
  description: string;
  projectType: string;
  tasks: number;
  goals: ProjectGoal[];
  milestones: ProjectMilestone[];
  timeline: ProjectTimelineStage[];
  /** True when the caller may edit fields, goals and milestones. */
  canEdit?: boolean;
};
