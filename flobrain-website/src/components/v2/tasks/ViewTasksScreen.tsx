"use client";

import Link from "next/link";
import { ChevronDown } from "lucide-react";
import { useMemo, useState } from "react";

import type { Task, TaskStatus } from "@/types/task";
import { TASK_STATUS_LABELS } from "@/lib/tasks";
import { formatAssigneeList, formatTaskListDate, taskListStatusLabel } from "@/lib/taskDisplay";
import { DesignScrollbar } from "./DesignScrollbar";

import "./TaskViews.css";

type StatusFilter = "all" | TaskStatus;

type ViewTasksScreenProps = {
  tasks?: readonly Task[];
  /** Shown in the table's accessible caption. */
  projectLabel?: string;
  /** When set, the status chip becomes a select that changes the task's status. */
  onStatusChange?: (task: Task, status: WritableStatus) => void;
};

type WritableStatus = Exclude<TaskStatus, "overdue">;

const ALL_STATUSES = Object.keys(TASK_STATUS_LABELS) as TaskStatus[];
const WRITABLE_STATUSES: readonly WritableStatus[] = ["pending", "active", "inactive", "completed"];

/**
 * View Tasks content from Lead Controls Figma (node 45:16 area).
 * Does not render shared Leadership nav or Create Team/Project/Task buttons.
 */
export function ViewTasksScreen({
  tasks = [],
  projectLabel = "ALL BOARDS",
  onStatusChange,
}: ViewTasksScreenProps) {
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");

  const visible = useMemo(() => {
    if (statusFilter === "all") return tasks;
    return tasks.filter((task) => task.status === statusFilter);
  }, [tasks, statusFilter]);

  return (
    <div className="fb-v2-tasks-view">
      {/* Centered column: toolbar width matches table; scroll sits beside table only */}
      <div className="fb-v2-tasks-main">
        <div className="fb-v2-tasks-view-toolbar">
          <label className="fb-v2-tasks-filter">
            <span className="fb-v2-tasks-filter-label">Filter by</span>
            <ChevronDown
              className="fb-v2-tasks-filter-chevron"
              size={9}
              strokeWidth={2.5}
              aria-hidden="true"
            />
            <select
              aria-label="Filter tasks by status"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}
            >
              <option value="all">All</option>
              {ALL_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {taskListStatusLabel(status)}
                </option>
              ))}
            </select>
          </label>
        </div>

        <DesignScrollbar
          className="fb-v2-tasks-table-shell"
          viewportClassName="fb-v2-tasks-table-wrap"
        >
          <table className="fb-v2-tasks-table">
            <caption className="sr-only">Tasks for {projectLabel}</caption>
            <colgroup>
              <col className="fb-v2-tasks-col-task" />
              <col className="fb-v2-tasks-col-created" />
              <col className="fb-v2-tasks-col-assigned" />
              <col className="fb-v2-tasks-col-status" />
              <col className="fb-v2-tasks-col-due" />
            </colgroup>
            <thead>
              <tr>
                <th scope="col">TASK</th>
                <th scope="col">Created by:</th>
                <th scope="col">Assigned to:</th>
                <th scope="col">STATUS</th>
                <th scope="col">DUE DATE</th>
              </tr>
            </thead>
            <tbody>
              {visible.length === 0 ? (
                <tr>
                  <td colSpan={5} className="fb-v2-tasks-empty">
                    {tasks.length === 0 ? "No tasks yet." : "No tasks match this filter."}
                  </td>
                </tr>
              ) : (
                visible.map((task) => (
                  <tr key={task.id}>
                    <td data-label="TASK">
                      <Link href={`/leadership/tasks/${task.id}`} className="fb-v2-tasks-name-link">
                        {task.title}
                      </Link>
                    </td>
                    <td data-label="Created by:">{task.createdBy.name}</td>
                    <td data-label="Assigned to:">{formatAssigneeList(task.assignedTo)}</td>
                    <td data-label="STATUS">
                      <span className="fb-v2-tasks-status" data-tone={task.status}>
                        {onStatusChange ? (
                          <select
                            className="fb-v2-tasks-status-select"
                            aria-label={`Status of ${task.title}`}
                            value={task.status}
                            onChange={(event) =>
                              onStatusChange(task, event.target.value as WritableStatus)
                            }
                          >
                            {task.status === "overdue" ? (
                              <option value="overdue" disabled>
                                {taskListStatusLabel("overdue")}
                              </option>
                            ) : null}
                            {WRITABLE_STATUSES.map((status) => (
                              <option key={status} value={status}>
                                {taskListStatusLabel(status)}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span>{taskListStatusLabel(task.status)}</span>
                        )}
                        <ChevronDown size={9} strokeWidth={2.5} aria-hidden="true" />
                      </span>
                    </td>
                    <td data-label="DUE DATE">{formatTaskListDate(task.dueDate)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </DesignScrollbar>
      </div>
    </div>
  );
}
