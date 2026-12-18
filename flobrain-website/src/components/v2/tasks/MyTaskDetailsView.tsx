"use client";

import { useQuery } from "@tanstack/react-query";

import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { fetchTask, fetchTaskSubmission, tasksKeys, toUiTask } from "@/lib/api/tasks";
import { MyTaskDetailsScreen } from "./MyTaskDetailsScreen";
import { TaskDetailState } from "./TaskDetailsView";
import { leadsTeam, useCurrentUser } from "@/hooks/useCurrentUser";
import { useCurrentUserId } from "./useTaskHelpers";

/** Intern task detail page: the task plus its submission workflow state. */
export function MyTaskDetailsView({ taskId }: { taskId: number }) {
  const currentUserId = useCurrentUserId();
  const currentUser = useCurrentUser().data;
  const task = useQuery({ queryKey: tasksKeys.detail(taskId), queryFn: () => fetchTask(taskId), retry: false });
  const submission = useQuery({
    queryKey: tasksKeys.submission(taskId),
    queryFn: () => fetchTaskSubmission(taskId),
    retry: false,
  });

  if (task.isLoading || submission.isLoading) {
    return (
      <TaskDetailState backHref="/tasks">
        <p role="status">Loading task…</p>
      </TaskDetailState>
    );
  }
  const error = task.error ?? submission.error;
  if (error || !task.data || !submission.data) {
    return (
      <TaskDetailState backHref="/tasks">
        <p role="alert">
          {apiErrorStatus(error) === 404
            ? "This task does not exist or you do not have access to it."
            : apiErrorMessage(error, "The task could not be loaded.")}
        </p>
      </TaskDetailState>
    );
  }
  return (
    <MyTaskDetailsScreen
      // Re-mount when the workflow moves on so the form starts from the new version.
      key={`${submission.data.workflow_status}-${submission.data.version}`}
      task={toUiTask(task.data)}
      taskId={taskId}
      submission={submission.data}
      currentUserId={currentUserId}
      isTeamLead={leadsTeam(currentUser, task.data.team_info?.id)}
    />
  );
}
