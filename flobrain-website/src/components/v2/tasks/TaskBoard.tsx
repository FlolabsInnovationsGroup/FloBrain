"use client";

import Link from "next/link";
import { Trash2 } from "lucide-react";
import { useState, type DragEvent, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import {
  TASK_BOARD_STATUSES,
  TASK_BOARD_STATUS_LABELS,
  TASK_TITLE_MAX,
  createBoardTask,
  deleteBoardTask,
  fetchTaskBoard,
  moveTaskInBoard,
  removeTaskFromBoard,
  tasksKeys,
  type BoardTaskApi,
  type TaskBoardApi,
  type TaskBoardScope,
  type TaskBoardStatus,
  updateBoardTask,
} from "@/lib/api/tasks";
import { formatAssigneeSummary, formatTaskListDate } from "@/lib/taskDisplay";
import { useInvalidateTasks } from "./useTaskHelpers";

import "./TaskViews.css";

type TaskBoardProps = {
  scope: TaskBoardScope;
  /** Where task cards link to, e.g. "/tasks" or "/leadership/tasks". */
  linkBase: string;
  /** Show the delete button (personal boards: always; team boards: team leads). */
  canDelete?: boolean;
};

type MoveVars = { taskId: number; to: TaskBoardStatus };

const DRAG_TYPE = "application/x-flobrain-task";

/**
 * Kanban board for a personal or team board. Moving a card (drag and drop, or the
 * per-card "Move to" select for keyboard users) PATCHes its status optimistically and
 * rolls back if the server refuses.
 */
export function TaskBoard({ scope, linkBase, canDelete = false }: TaskBoardProps) {
  const queryClient = useQueryClient();
  const invalidateTasks = useInvalidateTasks();
  const key = tasksKeys.board(scope);
  const [error, setError] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [dropTarget, setDropTarget] = useState<TaskBoardStatus | null>(null);

  const board = useQuery({ queryKey: key, queryFn: () => fetchTaskBoard(scope) });

  const move = useMutation({
    mutationFn: ({ taskId, to }: MoveVars) => updateBoardTask(scope, taskId, { status: to }),
    onMutate: async ({ taskId, to }: MoveVars) => {
      setError("");
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<TaskBoardApi>(key);
      if (previous) queryClient.setQueryData(key, moveTaskInBoard(previous, taskId, to));
      return { previous };
    },
    onError: (err, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
      setError(apiErrorMessage(err, "The task could not be moved."));
    },
    onSettled: invalidateTasks,
  });

  const remove = useMutation({
    mutationFn: (taskId: number) => deleteBoardTask(scope, taskId),
    onMutate: async (taskId: number) => {
      setError("");
      await queryClient.cancelQueries({ queryKey: key });
      const previous = queryClient.getQueryData<TaskBoardApi>(key);
      if (previous) queryClient.setQueryData(key, removeTaskFromBoard(previous, taskId));
      return { previous };
    },
    onError: (err, _id, context) => {
      if (context?.previous) queryClient.setQueryData(key, context.previous);
      setError(apiErrorMessage(err, "The task could not be deleted."));
    },
    onSettled: invalidateTasks,
  });

  const create = useMutation({
    mutationFn: (title: string) => createBoardTask(scope, { title, status: "todo" }),
    onSuccess: () => {
      setNewTitle("");
      invalidateTasks();
    },
    onError: (err) => setError(apiErrorMessage(err, "The task could not be created.")),
  });

  function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = newTitle.trim();
    if (!title) {
      setError("Enter a task title.");
      return;
    }
    if (title.length > TASK_TITLE_MAX) {
      setError(`Task titles can be at most ${TASK_TITLE_MAX} characters.`);
      return;
    }
    create.mutate(title);
  }

  function moveTask(task: BoardTaskApi, to: TaskBoardStatus) {
    if (task.status === to) return;
    move.mutate({ taskId: task.id, to });
  }

  function handleDrop(event: DragEvent<HTMLElement>, to: TaskBoardStatus) {
    event.preventDefault();
    setDropTarget(null);
    const taskId = Number(event.dataTransfer.getData(DRAG_TYPE));
    const task = TASK_BOARD_STATUSES.flatMap((status) => board.data?.tasks[status] ?? []).find(
      (item) => item.id === taskId
    );
    if (task) moveTask(task, to);
  }

  if (board.isLoading) {
    return (
      <p className="fb-v2-board-state" role="status">
        Loading board…
      </p>
    );
  }

  if (board.error || !board.data) {
    return (
      <div className="fb-v2-board-state" role="alert">
        <p>{apiErrorMessage(board.error, "The board could not be loaded.")}</p>
        <button type="button" className="fb-v2-board-btn" onClick={() => void board.refetch()}>
          Try again
        </button>
      </div>
    );
  }

  const data = board.data;
  const total = TASK_BOARD_STATUSES.reduce((sum, status) => sum + (data.tasks[status]?.length ?? 0), 0);

  return (
    <section className="fb-v2-board" aria-label={data.name}>
      <div className="fb-v2-board-toolbar">
        <h3 className="fb-v2-board-title">
          {data.name} <span className="fb-v2-board-count">· {total} tasks</span>
        </h3>
        <form className="fb-v2-board-add" onSubmit={handleCreate}>
          <label className="sr-only" htmlFor={`board-new-${data.id}`}>
            New task title
          </label>
          <input
            id={`board-new-${data.id}`}
            className="fb-v2-board-input"
            placeholder="Add a task to To Do"
            maxLength={TASK_TITLE_MAX}
            value={newTitle}
            onChange={(event) => setNewTitle(event.target.value)}
          />
          <button type="submit" className="fb-v2-board-btn" disabled={create.isPending}>
            {create.isPending ? "Adding…" : "Add"}
          </button>
        </form>
      </div>

      {error ? (
        <p className="fb-v2-board-error" role="alert">
          {error}
        </p>
      ) : null}

      <div className="fb-v2-board-columns">
        {TASK_BOARD_STATUSES.map((status) => {
          const tasks = data.tasks[status] ?? [];
          return (
            <section
              key={status}
              className="fb-v2-board-column"
              aria-label={`${TASK_BOARD_STATUS_LABELS[status]} (${tasks.length})`}
              data-drop={dropTarget === status ? "true" : undefined}
              onDragOver={(event) => {
                if (!event.dataTransfer.types.includes(DRAG_TYPE)) return;
                event.preventDefault();
                event.dataTransfer.dropEffect = "move";
                if (dropTarget !== status) setDropTarget(status);
              }}
              onDragLeave={() => setDropTarget((current) => (current === status ? null : current))}
              onDrop={(event) => handleDrop(event, status)}
            >
              <h4 className="fb-v2-board-column-title">
                {TASK_BOARD_STATUS_LABELS[status]}
                <span className="fb-v2-board-count">{tasks.length}</span>
              </h4>
              {tasks.length === 0 ? (
                <p className="fb-v2-board-empty">No tasks</p>
              ) : (
                <ul className="fb-v2-board-cards">
                  {tasks.map((task) => (
                    <li
                      key={task.id}
                      className="fb-v2-board-card"
                      draggable
                      onDragStart={(event) => {
                        event.dataTransfer.setData(DRAG_TYPE, String(task.id));
                        event.dataTransfer.effectAllowed = "move";
                      }}
                      onDragEnd={() => setDropTarget(null)}
                    >
                      <Link href={`${linkBase}/${task.id}`} className="fb-v2-board-card-title">
                        {task.title}
                      </Link>
                      <p className="fb-v2-board-card-meta">
                        <span data-priority={task.priority}>{task.priority}</span>
                        <span>Due {formatTaskListDate(task.due_date ?? "")}</span>
                      </p>
                      <p className="fb-v2-board-card-meta">{formatAssigneeSummary(task.assignees_info)}</p>
                      <div className="fb-v2-board-card-actions">
                        <label className="sr-only" htmlFor={`move-${task.id}`}>
                          Move {task.title}
                        </label>
                        <select
                          id={`move-${task.id}`}
                          className="fb-v2-board-select"
                          value={task.status}
                          onChange={(event) => moveTask(task, event.target.value as TaskBoardStatus)}
                        >
                          {TASK_BOARD_STATUSES.map((option) => (
                            <option key={option} value={option}>
                              {TASK_BOARD_STATUS_LABELS[option]}
                            </option>
                          ))}
                        </select>
                        {canDelete ? (
                          <button
                            type="button"
                            className="fb-v2-board-icon-btn"
                            aria-label={`Delete ${task.title}`}
                            onClick={() => {
                              if (window.confirm(`Delete "${task.title}"? This cannot be undone.`)) {
                                remove.mutate(task.id);
                              }
                            }}
                          >
                            <Trash2 size={14} aria-hidden="true" />
                          </button>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </section>
  );
}
