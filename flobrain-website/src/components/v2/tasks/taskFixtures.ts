// Test fixtures shaped exactly like the backend responses (see lib/api/tasks.ts).
import type {
  AssignmentTaskApi,
  BoardTaskApi,
  SubmissionStateApi,
  SubmissionVersionApi,
  TaskBoardApi,
  TaskDetailApi,
} from "@/lib/api/tasks";

export const LEAD = { id: "11111111-1111-4111-8111-111111111111", name: "Lena Lead" };
export const INTERN = { id: "22222222-2222-4222-8222-222222222222", name: "Ivan Intern" };

const base = {
  title: "Update Product Structure",
  description: "Rework the navigation.",
  status: "in_progress" as const,
  priority: "high" as const,
  due_date: "2027-01-05",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-10T10:00:00Z",
  team_info: { id: 7, name: "UX/UI Design" },
  ui_status: "active" as const,
  project_info: { id: 2, name: "FloHealth" },
  project_manager_info: LEAD,
  assignees_info: [INTERN],
  created_by_user: LEAD,
  sections: { objective: "Ship a clearer structure", acceptance_criteria: ["Mobile layouts included"] },
};

export function assignmentTask(overrides: Partial<AssignmentTaskApi> = {}): AssignmentTaskApi {
  return {
    ...base,
    id: 1,
    board: { id: 1, name: "UX/UI Design Board", board_type: "team" },
    created_by: LEAD.id,
    assigned_to: INTERN,
    ...overrides,
  };
}

export function boardTask(overrides: Partial<BoardTaskApi> = {}): BoardTaskApi {
  return { ...base, id: 1, completed_at: null, ...overrides };
}

export function detailTask(overrides: Partial<TaskDetailApi> = {}): TaskDetailApi {
  return {
    ...base,
    id: 1,
    board: 1,
    created_by: LEAD.id,
    assigned_to: INTERN.id,
    completed_at: null,
    completed_by: null,
    project: 2,
    project_manager: LEAD.id,
    comments: [],
    ...overrides,
  };
}

export function emptyBoard(overrides: Partial<TaskBoardApi> = {}): TaskBoardApi {
  return {
    id: 1,
    name: "Personal Board",
    board_type: "personal",
    created_at: "2026-12-01T10:00:00Z",
    tasks: { backlog: [], todo: [], in_progress: [], in_review: [], done: [], blocked: [] },
    ...overrides,
  };
}

export function version(overrides: Partial<SubmissionVersionApi> = {}): SubmissionVersionApi {
  return {
    id: 5,
    version: 1,
    status: "submitted",
    submitted_by: INTERN,
    submitted_at: "2026-12-12T15:30:00Z",
    deliverable_url: "https://figma.com/file/abc",
    deliverable_title: "Onboarding flow",
    deliverable_kind: "",
    note: "Updated the layouts.",
    files: [],
    review: null,
    ...overrides,
  };
}

export function submissionState(overrides: Partial<SubmissionStateApi> = {}): SubmissionStateApi {
  return {
    workflow_status: "in_progress",
    version: 0,
    reviewer: LEAD,
    current: null,
    previous: null,
    history: [],
    draft: null,
    can_submit: true,
    can_review: false,
    ...overrides,
  };
}
