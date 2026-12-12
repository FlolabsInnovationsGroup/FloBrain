import type {
  Task,
  TaskPerson,
  TaskPriority,
  TaskReference,
  TaskStatus,
  TaskSubmission,
} from "@/types/task";

import { mockPeople, mockProjects, mockTeams } from "./mockTaskOptions";

/**
 * Prototype rows for My Tasks. Replace with `api.getTasks()` once the backend exists.
 * `updatedAt` stands in for last accessed until the API returns that field.
 */
type MyTaskSeed = {
  id: string;
  title: string;
  teamId: string;
  projectId: string;
  assigneeIds: readonly string[];
  status: TaskStatus;
  /** How long ago the row was last accessed. */
  daysSinceAccess: number;
  /** Fixed due date for rows drawn from the intern task details reference. */
  dueDate?: string;
  priority?: TaskPriority;
  /** Fixed ISO datetime for rows with a hand-authored submission history. */
  createdAt?: string;
  /** Short display names for the details page (the picker keeps the full names). */
  assigneeDisplayNames?: Readonly<Record<string, string>>;
};

const seeds: readonly MyTaskSeed[] = [
  {
    id: "my-task-1",
    title: "Update Product Structure and Web Experience",
    teamId: "team-4",
    projectId: "project-flohealth",
    assigneeIds: ["person-3", "person-1", "person-2", "person-4", "person-5", "person-7"],
    assigneeDisplayNames: { "person-3": "Ceren G." },
    status: "active",
    dueDate: "2026-11-29",
    priority: "high",
    createdAt: "2026-11-05T09:00:00",
    daysSinceAccess: 0,
  },
  {
    id: "my-task-2",
    title: "Ship onboarding flow for caretakers",
    teamId: "team-1",
    projectId: "project-1",
    assigneeIds: ["person-3", "person-4", "person-5"],
    status: "active",
    createdAt: "2026-11-08T09:00:00",
    daysSinceAccess: 0,
  },
  {
    id: "my-task-3",
    title: "Write handoff notes for the design system",
    teamId: "team-4",
    projectId: "project-4",
    assigneeIds: ["person-7", "person-11"],
    status: "active",
    createdAt: "2026-11-04T09:00:00",
    daysSinceAccess: 1,
  },
  {
    id: "my-task-4",
    title: "Review Q3 analytics dashboard",
    teamId: "team-5",
    projectId: "project-2",
    assigneeIds: ["person-6"],
    status: "pending",
    daysSinceAccess: 2,
  },
  {
    id: "my-task-5",
    title: "Finalize robotics sprint scope",
    teamId: "team-3",
    projectId: "project-3",
    assigneeIds: ["person-8", "person-9"],
    status: "completed",
    createdAt: "2026-11-02T09:00:00",
    daysSinceAccess: 3,
  },
  {
    id: "my-task-6",
    title: "Backlog triage for the mobile MVP",
    teamId: "team-2",
    projectId: "project-1",
    assigneeIds: ["person-10"],
    status: "overdue",
    daysSinceAccess: 5,
  },
  {
    id: "my-task-7",
    title: "Audit memory graph performance",
    teamId: "team-2",
    projectId: "project-2",
    assigneeIds: ["person-12"],
    status: "pending",
    daysSinceAccess: 7,
  },
  {
    id: "my-task-8",
    title: "Prepare the stakeholder demo",
    teamId: "team-1",
    projectId: "project-3",
    assigneeIds: ["person-1", "person-5"],
    status: "completed",
    daysSinceAccess: 12,
  },
];

const REVIEWERS = {
  design: { id: "reviewer-design", name: "UX/UI Design lead" },
  frontend: { id: "reviewer-frontend", name: "Front End lead" },
  robotics: { id: "reviewer-robotics", name: "AI & Robotics lead" },
} as const;

const CEREN: TaskPerson = { id: "person-ceren", name: "Ceren Genc" };

/**
 * One row per workflow state so the details page can be checked without a backend:
 * my-task-1 in progress · my-task-2 in review · my-task-3 changes requested · my-task-5 approved.
 */
const submissions: Readonly<Record<string, TaskSubmission>> = {
  "my-task-1": {
    workflowStatus: "in_progress",
    reviewer: REVIEWERS.design,
    deliverableTitle: "Product structure & web experience · Figma",
    deliverableKind: "Figma design link",
    deliverableUrl: "figma.com/file/product-structure",
    note: "Updated the product structure, navigation, and responsive web layouts.\nThe design includes a handoff and notes for development.",
    files: [],
  },
  "my-task-2": {
    workflowStatus: "in_review",
    reviewer: REVIEWERS.frontend,
    submittedAt: "2026-11-22T15:05:00",
    deliverableTitle: "Caretaker onboarding flow",
    deliverableKind: "Figma design link",
    deliverableUrl: "flohealth.com/onboarding-flow",
    note: "Shipped the caretaker onboarding flow end to end, including the empty and error states.\nAdded a short walkthrough for the handoff.",
    files: [
      { id: "file-onboarding-spec", name: "onboarding-flow-spec.pdf", size: "2.4 MB" },
      { id: "file-onboarding-walkthrough", name: "caretaker-walkthrough.mp4", size: "18.1 MB" },
    ],
  },
  "my-task-3": {
    workflowStatus: "changes_requested",
    reviewer: REVIEWERS.design,
    submittedAt: "2026-11-22T15:05:00",
    deliverableTitle: "Design system handoff notes",
    deliverableKind: "Notion doc",
    deliverableUrl: "notion.so/design-system-handoff",
    note: "First pass at the handoff notes, covering tokens, components and the open questions for engineering.",
    files: [{ id: "file-handoff-v1", name: "handoff-notes-v1.pdf", size: "1.1 MB" }],
    review: {
      decision: "changes_requested",
      reviewer: REVIEWERS.design,
      reviewedAt: "2026-11-22T15:30:00",
      message: "Please resolve these two points before resubmitting:",
      requestedChanges: [
        "Add usage examples for the new spacing tokens.",
        "Call out which components are deprecated and what replaces them.",
      ],
    },
    previous: {
      submittedAt: "2026-11-22T15:05:00",
      deliverableTitle: "Design system handoff notes",
      deliverableKind: "Notion doc",
      deliverableUrl: "notion.so/design-system-handoff",
      note: "First pass at the handoff notes, covering tokens, components and the open questions for engineering.",
      files: [{ id: "file-handoff-v1", name: "handoff-notes-v1.pdf", size: "1.1 MB" }],
    },
  },
  "my-task-5": {
    workflowStatus: "approved",
    reviewer: REVIEWERS.robotics,
    submittedAt: "2026-11-22T15:05:00",
    deliverableTitle: "Sprint scope & demo checklist",
    deliverableKind: "Notion doc",
    deliverableUrl: "robo-sprint-scope.notion.site",
    note: "Final sprint scope with capacity, risks and the demo checklist for the stakeholder review.",
    files: [{ id: "file-sprint-scope", name: "sprint-scope-final.pdf", size: "860 KB" }],
    review: {
      decision: "approved",
      reviewer: REVIEWERS.robotics,
      reviewedAt: "2026-11-22T15:30:00",
      message: "The updated scope and demo checklist are clear. Approved.",
      requestedChanges: [],
    },
  },
};

function person(id: string): TaskPerson {
  const option = mockPeople.find((entry) => entry.id === id);
  return { id, name: option?.label ?? id };
}

function reference(id: string, options: readonly { id: string; label: string }[]): TaskReference {
  const option = options.find((entry) => entry.id === id);
  return { id, name: option?.label ?? id };
}

function dateDaysFromNow(days: number): Date {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date;
}

function emptySections(): Task["sections"] {
  return {
    objective: "",
    context: "",
    requirements: [],
    steps: [],
    deliverables: [],
    acceptanceCriteria: [],
  };
}

export const mockMyTasks: Task[] = seeds.map((seed) => ({
  id: seed.id,
  title: seed.title,
  description: seed.title,
  project: reference(seed.projectId, mockProjects),
  team: reference(seed.teamId, mockTeams),
  projectManager: person("person-3"),
  createdBy: CEREN,
  assignedTo: seed.assigneeIds.map((id) => ({
    id,
    name: seed.assigneeDisplayNames?.[id] ?? person(id).name,
  })),
  dueDate: seed.dueDate ?? dateDaysFromNow(14).toISOString().slice(0, 10),
  priority: seed.priority ?? "medium",
  status: seed.status,
  sections: emptySections(),
  submission: submissions[seed.id] ?? {
    workflowStatus: "in_progress",
    reviewer: REVIEWERS.design,
    files: [],
  },
  createdAt: seed.createdAt ?? dateDaysFromNow(-seed.daysSinceAccess - 14).toISOString(),
  updatedAt: dateDaysFromNow(-seed.daysSinceAccess).toISOString(),
}));

export function getMockMyTasks(): Task[] {
  return mockMyTasks;
}

export function getMockMyTask(id: string): Task | undefined {
  return mockMyTasks.find((task) => task.id === id);
}
