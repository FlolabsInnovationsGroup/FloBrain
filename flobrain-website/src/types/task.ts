// Shared V2 task types. Create Task, View Tasks and Task Details all build on these.
// Nothing here is persisted yet: there is no backend task model, so shapes are the agreed contract.

export type TaskPriority = "urgent" | "high" | "medium" | "low";
/** Projects have no "urgent" level (projects.Project.PRIORITY_CHOICES). */
export type ProjectPriority = Exclude<TaskPriority, "urgent">;

export type TaskStatus = "active" | "pending" | "overdue" | "inactive" | "completed";

/** Where the intern's work sits in the submit → review → approve loop. */
export type TaskWorkflowStatus = "in_progress" | "in_review" | "changes_requested" | "approved";

export type TaskReviewDecision = "changes_requested" | "approved";

/** A file included with a submission. */
export type TaskAttachment = {
  id: string;
  name: string;
  /** Human-readable size, e.g. "2.4 MB". */
  size: string;
};

/** The parts of a submission that stay fixed once it has been sent. */
export type TaskSubmissionSnapshot = {
  /** ISO datetime. */
  submittedAt: string;
  /** Friendly name shown in the submission row. */
  deliverableTitle?: string;
  /** Source label, e.g. "Figma design link". */
  deliverableKind?: string;
  /** Link to the deliverable (Figma, Notion, deployed build, …). */
  deliverableUrl: string;
  note: string;
  files: TaskAttachment[];
};

export type TaskReview = {
  decision: TaskReviewDecision;
  reviewer: TaskPerson;
  /** ISO datetime. */
  reviewedAt: string;
  message: string;
  /** Bullet list of requested updates, used when the decision is "changes_requested". */
  requestedChanges: string[];
};

/** Submission + review state shown on the intern task details page. */
export type TaskSubmission = {
  workflowStatus: TaskWorkflowStatus;
  /** Team lead who reviews the work. */
  reviewer: TaskPerson;
  /** Empty until the intern submits for the first time. */
  submittedAt?: string;
  /** Friendly name shown in the submission row. */
  deliverableTitle?: string;
  /** Source label, e.g. "Figma design link". */
  deliverableKind?: string;
  /** Link to the deliverable (Figma, Notion, deployed build, …). */
  deliverableUrl?: string;
  note?: string;
  files: TaskAttachment[];
  /** Present once a reviewer has made a decision. */
  review?: TaskReview;
  /** Earlier submission kept for context when changes were requested. */
  previous?: TaskSubmissionSnapshot;
};

export type TaskDetailSections = {
  objective: string;
  context: string;
  requirements: string[];
  steps: string[];
  deliverables: string[];
  acceptanceCriteria: string[];
};

export type TaskPerson = { id: string; name: string };

/** A project or team the task belongs to. */
export type TaskReference = { id: string; name: string };

/** A dropdown entry. */
export type TaskOption = { id: string; label: string };

/**
 * Shape the backend will return (GET /api/tasks/ and /api/tasks/:id/).
 * Used by View Tasks and Task Details, which can show names without extra lookups.
 */
export type Task = {
  id: string;
  title: string;
  description: string;
  project: TaskReference;
  team: TaskReference;
  projectManager: TaskPerson;
  /** "Created By". Set by the backend from the signed-in user, never sent by the form. */
  createdBy: TaskPerson;
  /** "Assigned To". These are the members picked in the form's "Add members" field. */
  assignedTo: TaskPerson[];
  /** ISO date, YYYY-MM-DD. */
  dueDate: string;
  priority: TaskPriority;
  status: TaskStatus;
  sections: TaskDetailSections;
  /** Intern-facing submit/review state. Optional for lead-created rows without a handoff. */
  submission?: TaskSubmission;
  /** ISO datetime, set by the backend. */
  createdAt: string;
  /** ISO datetime, set by the backend. */
  updatedAt: string;
};

/**
 * What Create Task submits (future body of POST /api/tasks/). IDs only, and no server-owned
 * fields such as id, createdBy or timestamps.
 */
export type CreateTaskInput = {
  title: string;
  description: string;
  projectId: string;
  teamId: string;
  projectManagerId: string;
  /** Becomes `Task.assignedTo`. May be empty: assigning members is optional. */
  assigneeIds: string[];
  /** ISO date, YYYY-MM-DD. */
  dueDate: string;
  priority: TaskPriority;
  status: TaskStatus;
  sections: TaskDetailSections;
};
