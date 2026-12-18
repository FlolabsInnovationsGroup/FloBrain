"use client";

import Link from "next/link";
import { ChevronLeft } from "lucide-react";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";

import type { Task, TaskStatus } from "@/types/task";
import { CollapsibleSection } from "@/components/v2/form/CollapsibleSection";
import { apiErrorMessage } from "@/lib/api/common";
import {
  assignTask,
  unassignTask,
  updateTask,
  type TaskWritableUiStatus,
} from "@/lib/api/tasks";
import { fetchUserDirectory, usersKeys } from "@/lib/api/users";
import { formatAssigneeSummary, formatTaskListDate, taskListStatusLabel } from "@/lib/taskDisplay";

import { DesignScrollbar } from "./DesignScrollbar";
import { TaskCollaborationPanels } from "./TaskCollaborationPanels";
import { TaskReviewPanel } from "./TaskReviewPanel";
import { useInvalidateTasks } from "./useTaskHelpers";

import "./TaskViews.css";
import "./CreateTaskForm.css";

const DETAIL_SECTIONS: readonly {
  key: keyof Task["sections"];
  title: string;
}[] = [
  { key: "objective", title: "Objective" },
  { key: "context", title: "Context" },
  { key: "requirements", title: "Requirements" },
  { key: "steps", title: "Steps" },
  { key: "deliverables", title: "Deliverables" },
  { key: "acceptanceCriteria", title: "Acceptance Criteria" },
];

const WRITABLE_STATUSES: readonly TaskWritableUiStatus[] = ["pending", "active", "inactive", "completed"];

type TaskDetailsScreenProps = {
  task: Task;
  /** Numeric task id used by the API. */
  taskId: number;
  currentUserId?: string;
  /** Viewer leads the task's team (may remove others' updates, resources, ideas). */
  isTeamLead?: boolean;
};

function sectionBody(value: string | string[]) {
  if (Array.isArray(value)) {
    if (value.length === 0) return <p className="fb-v2-task-detail-empty">No items yet.</p>;
    return (
      <ul className="fb-v2-task-detail-list">
        {value.map((item, index) => (
          <li key={`${index}-${item}`}>{item}</li>
        ))}
      </ul>
    );
  }
  if (!value.trim()) return <p className="fb-v2-task-detail-empty">No content yet.</p>;
  return <p className="fb-v2-task-detail-prose">{value}</p>;
}

function sectionFilled(value: string | string[]) {
  return Array.isArray(value) ? value.length > 0 : value.trim().length > 0;
}

function BackToTasksLink() {
  return (
    <Link href="/leadership/tasks" className="fb-v2-task-detail-back">
      <ChevronLeft size={12} strokeWidth={2.5} aria-hidden="true" />
      Back to tasks
    </Link>
  );
}

/**
 * Task Details template from Lead Controls Figma (node 47:207).
 * "Back to tasks" renders inline above the detail content, below the shared nav band.
 */
function StatusControl({ task, taskId }: { task: Task; taskId: number }) {
  const invalidateTasks = useInvalidateTasks();
  const [status, setStatus] = useState<TaskStatus>(task.status);
  const [error, setError] = useState("");
  const mutation = useMutation({
    mutationFn: (next: TaskWritableUiStatus) => updateTask(taskId, { status: next }),
    onMutate: (next) => {
      setError("");
      const previous = status;
      setStatus(next);
      return { previous };
    },
    onSuccess: (updated) => setStatus(updated.ui_status),
    onError: (err, _next, context) => {
      if (context) setStatus(context.previous);
      setError(apiErrorMessage(err, "The status could not be changed."));
    },
    onSettled: invalidateTasks,
  });

  return (
    <>
      <select
        aria-label="Change status"
        className="fb-v2-board-select"
        data-tone={status}
        value={status}
        disabled={mutation.isPending}
        onChange={(event) => mutation.mutate(event.target.value as TaskWritableUiStatus)}
      >
        {status === "overdue" ? (
          <option value="overdue" disabled>
            {taskListStatusLabel("overdue")}
          </option>
        ) : null}
        {WRITABLE_STATUSES.map((option) => (
          <option key={option} value={option}>
            {taskListStatusLabel(option)}
          </option>
        ))}
      </select>
      {error ? (
        <span className="fb-v2-collab-error" role="alert">
          {" "}
          {error}
        </span>
      ) : null}
    </>
  );
}

/** Assign a team member (POST /assign/) or clear the primary assignee (DELETE /assign/). */
function AssignControl({ task, taskId }: { task: Task; taskId: number }) {
  const invalidateTasks = useInvalidateTasks();
  const [userId, setUserId] = useState("");
  const [error, setError] = useState("");
  const teamId = Number(task.team.id);
  const query = { team_id: teamId, page_size: 100 };
  const members = useQuery({
    queryKey: usersKeys.directory(query),
    queryFn: () => fetchUserDirectory(query),
    enabled: Number.isSafeInteger(teamId) && teamId > 0,
  });
  const onError = (err: unknown) => setError(apiErrorMessage(err, "The assignment could not be changed."));
  const assign = useMutation({
    mutationFn: (id: string) => assignTask(taskId, id),
    onSuccess: () => {
      setUserId("");
      setError("");
      invalidateTasks();
    },
    onError,
  });
  const unassign = useMutation({
    mutationFn: () => unassignTask(taskId),
    onSuccess: () => {
      setError("");
      invalidateTasks();
    },
    onError,
  });

  if (!members.data) return null;
  const assignedIds = new Set(task.assignedTo.map((person) => person.id));
  const candidates = members.data.results.filter((person) => !assignedIds.has(person.id));

  return (
    <div className="fb-v2-assign">
      <label className="sr-only" htmlFor={`assign-${taskId}`}>
        Assign a team member
      </label>
      <select
        id={`assign-${taskId}`}
        className="fb-v2-board-select"
        value={userId}
        onChange={(event) => setUserId(event.target.value)}
      >
        <option value="">Assign someone…</option>
        {candidates.map((person) => (
          <option key={person.id} value={person.id}>
            {person.name}
          </option>
        ))}
      </select>
      <button
        type="button"
        className="fb-v2-board-btn"
        disabled={!userId || assign.isPending}
        onClick={() => assign.mutate(userId)}
      >
        Assign
      </button>
      {task.assignedTo.length > 0 ? (
        <button
          type="button"
          className="fb-v2-board-btn"
          disabled={unassign.isPending}
          onClick={() => unassign.mutate()}
        >
          Unassign {task.assignedTo[0].name}
        </button>
      ) : null}
      {error ? (
        <p className="fb-v2-collab-error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export function TaskDetailsScreen({ task, taskId, currentUserId, isTeamLead }: TaskDetailsScreenProps) {
  const isTaskCreator = Boolean(currentUserId) && task.createdBy.id === currentUserId;
  return (
    <div className="fb-v2-task-detail" data-fb-v2-task-detail="">
      <BackToTasksLink />

      <DesignScrollbar className="fb-v2-task-detail-row" viewportClassName="fb-v2-task-detail-lead">
        <div className="fb-v2-task-detail-main">
          <h2 className="fb-v2-task-detail-title">{task.title}</h2>

          <dl className="fb-v2-task-detail-meta">
            <div>
              <dt>Assignees:</dt>
              <dd>{formatAssigneeSummary(task.assignedTo)}</dd>
            </div>
            <div>
              <dt>Status:</dt>
              <dd data-tone={task.status}>
                <StatusControl key={task.status} task={task} taskId={taskId} />
              </dd>
            </div>
            <div>
              <dt>Team:</dt>
              <dd>{task.team.name}</dd>
            </div>
            <div>
              <dt>Project</dt>
              <dd>{task.project.name}</dd>
            </div>
            <div>
              <dt>Due:</dt>
              <dd>{formatTaskListDate(task.dueDate)}</dd>
            </div>
            <div>
              <dt>Created by:</dt>
              <dd>{task.createdBy.name}</dd>
            </div>
          </dl>

          {task.team.id !== "personal" ? <AssignControl task={task} taskId={taskId} /> : null}

          {task.description ? <p className="fb-v2-task-detail-prose">{task.description}</p> : null}

          <div className="fb-v2-task-sections fb-v2-task-detail-sections">
            {DETAIL_SECTIONS.map((section) => {
              const value = task.sections[section.key];
              return (
                <CollapsibleSection
                  key={section.key}
                  title={section.title}
                  filled={sectionFilled(value)}
                >
                  {sectionBody(value)}
                </CollapsibleSection>
              );
            })}
          </div>

          <TaskReviewPanel taskId={taskId} />

          <TaskCollaborationPanels
            taskId={taskId}
            currentUserId={currentUserId}
            isTaskCreator={isTaskCreator}
            isTeamLead={isTeamLead}
          />
        </div>
      </DesignScrollbar>
    </div>
  );
}
