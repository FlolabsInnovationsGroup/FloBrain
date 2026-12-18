import { formatIsoDate } from "@/lib/v2-api";
import type { ProjectApi, ProjectDetailApi, ProjectStatusApi } from "@/lib/api/projects";

import type { Project, ProjectDetail, ProjectStatus } from "./types";

export function projectStatusLabel(status: ProjectStatusApi | string): ProjectStatus {
  if (status === "at_risk") return "At Risk";
  if (status === "completed") return "Completed";
  return "On Track";
}

/** Normalize a `ProjectApi` row into the view model used by the projects screens. */
export function mapProject(project: ProjectApi): Project {
  return {
    id: String(project.id),
    name: project.name,
    teamLead: project.team_lead || "—",
    team: project.team,
    interns: project.interns,
    progress: project.progress,
    status: projectStatusLabel(project.status),
    targetDate: formatIsoDate(project.target_date),
  };
}

export function mapProjectDetail(project: ProjectDetailApi): ProjectDetail {
  return {
    ...mapProject(project),
    description: project.description ?? "",
    projectType: project.project_type || "—",
    tasks: project.tasks,
    goals: project.goals.map((goal) => ({ id: String(goal.id), label: goal.label, done: goal.done })),
    milestones: project.milestones.map((milestone) => ({
      id: String(milestone.id),
      label: milestone.label,
      progress: milestone.progress,
      targetDate: milestone.target_date ?? "",
    })),
    timeline: project.timeline.map((stage) => ({
      id: String(stage.id),
      label: stage.label,
      date: formatIsoDate(stage.date),
      state: stage.state,
    })),
    canEdit: project.can_edit,
  };
}
