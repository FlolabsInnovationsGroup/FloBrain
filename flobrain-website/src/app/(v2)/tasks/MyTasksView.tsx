"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";

import { MyTasksScreen } from "@/components/v2/tasks/MyTasksScreen";
import { TaskBoard } from "@/components/v2/tasks/TaskBoard";
import { TaskReportSummary } from "@/components/v2/tasks/TaskReportSummary";
import { apiErrorMessage } from "@/lib/api/common";
import { toUiTask } from "@/lib/api/tasks";
import { fetchTasksAssignedToMe, fetchTasksCreatedByMe, v2Keys } from "@/lib/v2-api";
import type { Task } from "@/types/task";

import "@/components/v2/tasks/TaskViews.css";

function dedupeById(tasks: Task[]): Task[] {
  const seen = new Set<string>();

  return tasks.filter((task) => {
    if (seen.has(task.id)) return false;

    seen.add(task.id);
    return true;
  });
}

type View = "list" | "board";

/** My Tasks: tasks assigned to or created by me, my personal kanban board, and a summary. */
export function MyTasksView() {
  const [view, setView] = useState<View>("list");

  const assigned = useQuery({
    queryKey: v2Keys.tasksAssignedToMe,
    queryFn: fetchTasksAssignedToMe,
    retry: false,
  });

  const created = useQuery({
    queryKey: v2Keys.tasksCreatedByMe,
    queryFn: fetchTasksCreatedByMe,
    retry: false,
  });

  const loading = assigned.isLoading || created.isLoading;
  const error = assigned.error ?? created.error;
  const tasks = dedupeById([...(assigned.data ?? []), ...(created.data ?? [])].map(toUiTask));

  return (
    <div className="fb-v2-mytasks">
      <TaskReportSummary query={{ scope: "all" }} linkBase="/tasks" />

      <div className="fb-v2-tabs" role="tablist" aria-label="Task views">
        <button
          type="button"
          role="tab"
          aria-selected={view === "list"}
          className="fb-v2-tab"
          onClick={() => setView("list")}
        >
          My tasks
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={view === "board"}
          className="fb-v2-tab"
          onClick={() => setView("board")}
        >
          Personal board
        </button>
      </div>

      {view === "board" ? (
        <TaskBoard scope={{ kind: "personal" }} linkBase="/tasks" canDelete />
      ) : loading ? (
        <p className="fb-v2-board-state" role="status">
          Loading tasks…
        </p>
      ) : error && tasks.length === 0 ? (
        <div className="fb-v2-board-state" role="alert">
          <p>{apiErrorMessage(error, "Your tasks could not be loaded.")}</p>
          <button
            type="button"
            className="fb-v2-board-btn"
            onClick={() => {
              void assigned.refetch();
              void created.refetch();
            }}
          >
            Try again
          </button>
        </div>
      ) : (
        <MyTasksScreen tasks={tasks} />
      )}
    </div>
  );
}
