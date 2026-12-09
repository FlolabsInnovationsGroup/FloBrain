import { formatIsoDate, type ProjectApi } from "@/lib/v2-api";

import type {
  Project,
  ProjectDetail,
  ProjectGoal,
  ProjectMilestone,
  ProjectStatus,
  ProjectTimelineStage,
} from "./types";

export const mockProjects: Project[] = [
  {
    id: "1",
    name: "FloHealth",
    teamLead: "Mohamed",
    team: "UX/UI Design",
    interns: 12,
    progress: 68,
    status: "On Track",
    targetDate: "Nov. 2026",
  },
  {
    id: "2",
    name: "FloBrain Dashboard",
    teamLead: "Sarah Jenkins",
    team: "Engineering",
    interns: 5,
    progress: 60,
    status: "At Risk",
    targetDate: "Dec 20, 2026",
  },
  {
    id: "3",
    name: "AI Assistant",
    teamLead: "Alex Rivera",
    team: "AI & Data",
    interns: 4,
    progress: 90,
    status: "On Track",
    targetDate: "Nov 30, 2026",
  },
  {
    id: "4",
    name: "Automation Platform",
    teamLead: "David Kim",
    team: "Automation",
    interns: 2,
    progress: 100,
    status: "Completed",
    targetDate: "Nov 10, 2026",
  },
  {
    id: "5",
    name: "Mobile Application",
    teamLead: "Elena Rostova",
    team: "Frontend",
    interns: 3,
    progress: 35,
    status: "At Risk",
    targetDate: "Jan 15, 2027",
  },
];

const FLOHEALTH_DETAIL: Pick<
  ProjectDetail,
  "description" | "projectType" | "tasks" | "goals" | "milestones" | "timeline"
> = {
  description:
    "Design and develop the FloHealth Buddy experience, including UX/UI, core features, and MVP for wellness, motivation, and personal health tracking.",
  projectType: "Product (MVP)",
  tasks: 7,
  goals: [
    { id: "goal-scope", label: "Finalize project scope & MVP", done: true },
    { id: "goal-design", label: "Complete UX/UI design & prototype", done: true },
    { id: "goal-testing", label: "User testing & iteration", done: false },
    { id: "goal-release", label: "Prepare for MVP release", done: false },
  ],
  milestones: [
    { id: "milestone-discovery", label: "Discovery & Planning", progress: 100 },
    { id: "milestone-design", label: "UX/UI Design", progress: 100 },
    { id: "milestone-prototype", label: "Prototype & Testing", progress: 60 },
    { id: "milestone-development", label: "MVP Development", progress: 20 },
    { id: "milestone-launch", label: "Release & Launch", progress: 0 },
  ],
  timeline: [
    { id: "timeline-discovery", label: "Discovery", date: "Jun. 2026", state: "done" },
    { id: "timeline-design", label: "UX/UI Design", date: "Jul. 2026", state: "done" },
    { id: "timeline-prototype", label: "Prototype", date: "Aug. 2026", state: "current" },
    { id: "timeline-development", label: "MVP Dev", date: "Sept. 2026", state: "upcoming" },
    { id: "timeline-launch", label: "Launch", date: "Nov. 2026", state: "upcoming" },
  ],
};

const GENERIC_MILESTONE_LABELS = [
  "Discovery & Planning",
  "UX/UI Design",
  "Prototype & Testing",
  "MVP Development",
  "Release & Launch",
] as const;

const GENERIC_TIMELINE = [
  { id: "discovery", label: "Discovery", date: "Jun. 2026" },
  { id: "design", label: "UX/UI Design", date: "Jul. 2026" },
  { id: "prototype", label: "Prototype", date: "Aug. 2026" },
  { id: "development", label: "MVP Dev", date: "Sept. 2026" },
  { id: "launch", label: "Launch", date: "Nov. 2026" },
] as const;

function clampProgress(value: number): number {
  return Math.min(100, Math.max(0, Math.round(value)));
}

function buildGoals(progress: number): ProjectGoal[] {
  const completedGoals = progress >= 80 ? 3 : progress >= 50 ? 2 : progress >= 25 ? 1 : 0;

  return [
    "Finalize project scope & MVP",
    "Complete UX/UI design & prototype",
    "User testing & iteration",
    "Prepare for MVP release",
  ].map((label, index) => ({
    id: `goal-${index + 1}`,
    label,
    done: index < completedGoals,
  }));
}

function buildMilestones(progress: number): ProjectMilestone[] {
  return GENERIC_MILESTONE_LABELS.map((label, index) => ({
    id: `milestone-${index + 1}`,
    label,
    progress: clampProgress(progress - index * 20),
  }));
}

function buildTimeline(progress: number): ProjectTimelineStage[] {
  const currentIndex = Math.min(4, Math.floor(progress / 24));

  return GENERIC_TIMELINE.map((stage, index) => ({
    ...stage,
    id: `timeline-${stage.id}`,
    state: index < currentIndex ? "done" : index === currentIndex ? "current" : "upcoming",
  }));
}

/** Fill the Figma project-details content for a project from the projects list. */
export function buildProjectDetail(project: Project): ProjectDetail {
  if (project.name.trim().toLowerCase() === "flohealth") {
    return {
      ...project,
      ...FLOHEALTH_DETAIL,
      goals: FLOHEALTH_DETAIL.goals.map((goal) => ({ ...goal })),
      milestones: FLOHEALTH_DETAIL.milestones.map((milestone) => ({ ...milestone })),
      timeline: FLOHEALTH_DETAIL.timeline.map((stage) => ({ ...stage })),
    };
  }

  const progress = clampProgress(project.progress);

  return {
    ...project,
    description: `Design and develop the ${project.name} experience, including UX/UI, core features, and MVP delivery for the ${project.team} team.`,
    projectType: "Product (MVP)",
    tasks: Math.max(3, Math.round(project.interns * 0.9) + 3),
    goals: buildGoals(progress),
    milestones: buildMilestones(progress),
    timeline: buildTimeline(progress),
  };
}

export function getMockProjectDetail(id: string): ProjectDetail | undefined {
  const project =
    mockProjects.find((item) => item.id === id) ??
    (id === "project-flohealth" || id === "flohealth"
      ? mockProjects.find((item) => item.name === "FloHealth")
      : undefined);

  return project ? buildProjectDetail(project) : undefined;
}

function normalizeProjectStatus(status: string): ProjectStatus {
  if (status === "at_risk") return "At Risk";
  if (status === "completed") return "Completed";
  return "On Track";
}

/** Normalize a `ProjectApi` row into the view model used by the projects screens. */
export function mapProject(project: ProjectApi): Project {
  return {
    id: String(project.id),
    name: project.name,
    teamLead: project.team_lead,
    team: project.team,
    interns: project.interns,
    progress: project.progress,
    status: normalizeProjectStatus(project.status),
    targetDate: formatIsoDate(project.target_date),
  };
}
