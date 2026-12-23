"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";

import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { fetchTask, tasksKeys, toUiTask } from "@/lib/api/tasks";
import { TaskDetailsScreen } from "./TaskDetailsScreen";
import { leadsTeam, useCurrentUser } from "@/hooks/useCurrentUser";
import { useCurrentUserId } from "./useTaskHelpers";

import "./TaskViews.css";

export function TaskDetailState({ backHref, children }: { backHref: string; children: ReactNode }) {
  return (
    <div className="fb-v2-task-detail" data-fb-v2-task-detail="">
      <div className="fb-v2-board-state">
        {children}
        <Link href={backHref} className="fb-v2-task-detail-back">
          Back to tasks
        </Link>
      </div>
    </div>
  );
}

/** Lead task detail page: GET /api/tasks/{id}/ then the detail screen. */
export function TaskDetailsView({ taskId }: { taskId: number }) {
  const currentUserId = useCurrentUserId();
  const currentUser = useCurrentUser().data;
  const task = useQuery({ queryKey: tasksKeys.detail(taskId), queryFn: () => fetchTask(taskId), retry: false });

  if (task.isLoading) {
    return (
      <TaskDetailState backHref="/leadership/tasks">
        <p role="status">Loading task…</p>
      </TaskDetailState>
    );
  }
  if (task.error || !task.data) {
    return (
      <TaskDetailState backHref="/leadership/tasks">
        <p role="alert">
          {apiErrorStatus(task.error) === 404
            ? "This task does not exist or you do not have access to it."
            : apiErrorMessage(task.error, "The task could not be loaded.")}
        </p>
      </TaskDetailState>
    );
  }
  const uiTask = toUiTask(task.data);
  return (
    <TaskDetailsScreen
      task={uiTask}
      taskId={taskId}
      currentUserId={currentUserId}
      isTeamLead={leadsTeam(currentUser, uiTask.team.id)}
    />
  );
}

