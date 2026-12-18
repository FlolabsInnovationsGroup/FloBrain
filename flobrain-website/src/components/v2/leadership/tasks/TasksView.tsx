"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { TaskBoard } from "@/components/v2/tasks/TaskBoard";
import { leadsTeam, useCurrentUser } from "@/hooks/useCurrentUser";
import { TaskReportSummary } from "@/components/v2/tasks/TaskReportSummary";
import { ViewTasksScreen } from "@/components/v2/tasks/ViewTasksScreen";
import { useInvalidateTasks } from "@/components/v2/tasks/useTaskHelpers";
import { apiErrorMessage } from "@/lib/api/common";
import { toUiTask, updateTask, type TaskWritableUiStatus } from "@/lib/api/tasks";
import {
  fetchTasksCreatedByMe,
  fetchTeams,
  v2Keys,
  type AssignedTaskApi,
} from "@/lib/v2-api";

import "@/components/v2/tasks/TaskViews.css";

type View = "list" | "board";
type StatusVars = { taskId: number; status: TaskWritableUiStatus };

/**
 * Leadership Tasks: tasks I created (with inline status changes), a team kanban board,
 * and the task report for the chosen scope.
 */
export function TasksView() {
  const queryClient = useQueryClient();
  const invalidateTasks = useInvalidateTasks();
  const [view, setView] = useState<View>("list");
  const [teamChoice, setTeamChoice] = useState<number | null>(null);
  const [error, setError] = useState("");

  const created = useQuery({
    queryKey: v2Keys.tasksCreatedByMe,
    queryFn: fetchTasksCreatedByMe,
  });
  const teams = useQuery({ queryKey: v2Keys.teams, queryFn: fetchTeams });
  const teamId = teamChoice ?? teams.data?.[0]?.id ?? null;
  const currentUser = useCurrentUser().data;

  const changeStatus = useMutation({
    mutationFn: ({ taskId, status }: StatusVars) => updateTask(taskId, { status }),
    onMutate: async ({ taskId, status }: StatusVars) => {
      setError("");
      await queryClient.cancelQueries({ queryKey: v2Keys.tasksCreatedByMe });
      const previous = queryClient.getQueryData<AssignedTaskApi[]>(v2Keys.tasksCreatedByMe);
      if (previous) {
        queryClient.setQueryData<AssignedTaskApi[]>(
          v2Keys.tasksCreatedByMe,
          previous.map((task) => (task.id === taskId ? { ...task, ui_status: status } : task))
        );
      }
      return { previous };
    },
    onError: (err, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(v2Keys.tasksCreatedByMe, context.previous);
      setError(apiErrorMessage(err, "The status could not be changed."));
    },
    onSettled: invalidateTasks,
  });

  const tasks = (created.data ?? []).map(toUiTask);

  return (
    <div className="fb-v2-leadership-tasks">
      <TaskReportSummary
        query={teamId !== null && view === "board" ? { team_id: teamId } : { scope: "all" }}
        linkBase="/leadership/tasks"
      />

      <div className="fb-v2-tabs" role="tablist" aria-label="Task views">
        <button
          type="button"
          role="tab"
          aria-selected={view === "list"}
          className="fb-v2-tab"
          onClick={() => setView("list")}
        >
          Created by me
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === "board"}
          className="fb-v2-tab"
          onClick={() => setView("board")}
        >
          Team board
        </button>
        {view === "board" && teams.data && teams.data.length > 0 ? (
          <label className="fb-v2-tab-select">
            <span className="sr-only">Team</span>
            <select
              className="fb-v2-board-select"
              value={teamId ?? ""}
              onChange={(event) => setTeamChoice(Number(event.target.value))}
            >
              {teams.data.map((team) => (
                <option key={team.id} value={team.id}>
                  {team.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>

      {error ? (
        <p className="fb-v2-board-error" role="alert">
          {error}
        </p>
      ) : null}

      {view === "board" ? (
        teams.isLoading ? (
          <p className="fb-v2-board-state" role="status">
            Loading teams…
          </p>
        ) : teamId === null ? (
          <p className="fb-v2-board-state">You are not on a team yet.</p>
        ) : (
          // Team leads may delete; the backend refuses others with a clear message.
          <TaskBoard
            key={teamId}
            scope={{ kind: "team", teamId }}
            linkBase="/leadership/tasks"
            // Backend: only the team's leads may delete team tasks.
            canDelete={leadsTeam(currentUser, teamId)}
          />
        )
      ) : created.isLoading ? (
        <p className="fb-v2-board-state" role="status">
          Loading tasks…
        </p>
      ) : created.error ? (
        <div className="fb-v2-board-state" role="alert">
          <p>{apiErrorMessage(created.error, "Tasks could not be loaded.")}</p>
          <button type="button" className="fb-v2-board-btn" onClick={() => void created.refetch()}>
            Try again
          </button>
        </div>
      ) : (
        <ViewTasksScreen
          tasks={tasks}
          projectLabel="ALL BOARDS"
          onStatusChange={(task, status) => changeStatus.mutate({ taskId: Number(task.id), status })}
        />
      )}
    </div>
  );
}
