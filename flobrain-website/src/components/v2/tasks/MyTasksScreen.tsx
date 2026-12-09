"use client";

import { ChevronDown } from "lucide-react";
import { useMemo, useState } from "react";

import { taskListStatusLabel } from "@/lib/taskDisplay";
import type { Task, TaskStatus } from "@/types/task";
import { getMockMyTasks } from "./mockMyTasks";

type FilterOption = { id: string; label: string };

type FilterSelectProps = {
  label: string;
  value: string;
  options: readonly FilterOption[];
  allLabel: string;
  onChange: (value: string) => void;
};

type MyTasksScreenProps = {
  tasks?: readonly Task[];
  now?: Date;
};

const AVATAR_TONES = 5;
const FILLER_ROWS = 12;

const STATUS_TONE: Record<TaskStatus, string> = {
  active: "progress",
  completed: "done",
  pending: "warning",
  overdue: "error",
  inactive: "idle",
};

function FilterSelect({ label, value, options, allLabel, onChange }: FilterSelectProps) {
  return (
    <label className="fb-v2-mytasks-select">
      <select
        aria-label={`Filter by ${label.toLowerCase()}`}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="all">{allLabel}</option>
        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
      <ChevronDown size={14} strokeWidth={2} aria-hidden="true" />
    </label>
  );
}

function getInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);

  if (words.length >= 2) {
    return `${words[0][0]}${words[1][0]}`.toUpperCase();
  }

  return words[0]?.slice(0, 2).toUpperCase() || "?";
}

function assigneeTone(id: string): string {
  let hash = 0;

  for (const character of id) {
    hash = (hash * 31 + character.charCodeAt(0)) >>> 0;
  }

  return String(hash % AVATAR_TONES);
}

export function formatLastAccessed(iso: string, now: Date): string {
  const accessed = new Date(iso);

  if (Number.isNaN(accessed.getTime())) return iso;

  const startOfDay = (date: Date) =>
    new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();

  const days = Math.round((startOfDay(now) - startOfDay(accessed)) / 86_400_000);

  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";

  return `${days} days ago`;
}

export function MyTasksScreen({ tasks = getMockMyTasks(), now = new Date() }: MyTasksScreenProps) {
  const [teamFilter, setTeamFilter] = useState("all");
  const [projectFilter, setProjectFilter] = useState("all");

  const teamOptions = useMemo(
    () =>
      Array.from(
        new Map(
          tasks.map((task) => [task.team.id, { id: task.team.id, label: task.team.name }])
        ).values()
      ).sort((a, b) => a.label.localeCompare(b.label)),
    [tasks]
  );

  const projectOptions = useMemo(
    () =>
      Array.from(
        new Map(
          tasks.map((task) => [task.project.id, { id: task.project.id, label: task.project.name }])
        ).values()
      ).sort((a, b) => a.label.localeCompare(b.label)),
    [tasks]
  );

  const visibleTasks = useMemo(
    () =>
      tasks.filter(
        (task) =>
          (teamFilter === "all" || task.team.id === teamFilter) &&
          (projectFilter === "all" || task.project.id === projectFilter)
      ),
    [tasks, teamFilter, projectFilter]
  );

  const fillerCount = Math.max(0, FILLER_ROWS - Math.max(visibleTasks.length, 1));

  return (
    <div className="fb-v2-mytasks">
      <div className="fb-v2-mytasks-filters">
        <FilterSelect
          label="Teams"
          allLabel="Teams"
          value={teamFilter}
          options={teamOptions}
          onChange={setTeamFilter}
        />
        <FilterSelect
          label="Projects"
          allLabel="Projects"
          value={projectFilter}
          options={projectOptions}
          onChange={setProjectFilter}
        />
      </div>

      <div className="fb-v2-mytasks-box">
        <table className="fb-v2-mytasks-table">
          <caption className="sr-only">
            My tasks, {visibleTasks.length} shown, filtered by team and project
          </caption>

          <colgroup>
            <col style={{ width: "24%" }} />
            <col style={{ width: "15%" }} />
            <col style={{ width: "15%" }} />
            <col style={{ width: "15%" }} />
            <col style={{ width: "14%" }} />
            <col style={{ width: "17%" }} />
          </colgroup>

          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Team</th>
              <th scope="col">Project</th>
              <th scope="col">Assignees</th>
              <th scope="col">Last accessed</th>
              <th scope="col">Status</th>
            </tr>
          </thead>

          <tbody>
            {visibleTasks.length === 0 ? (
              <tr>
                <td colSpan={6} className="fb-v2-mytasks-empty">
                  No tasks match these filters.
                </td>
              </tr>
            ) : (
              visibleTasks.map((task) => {
                const shownAssignees = task.assignedTo.slice(0, 3);
                const extraCount = task.assignedTo.length - shownAssignees.length;

                return (
                  <tr key={task.id}>
                    <td>{task.title}</td>
                    <td>{task.team.name}</td>
                    <td>{task.project.name}</td>
                    <td>
                      {task.assignedTo.length === 0 ? (
                        <span aria-label="No assignees">-</span>
                      ) : (
                        <div className="fb-v2-mytasks-avatars">
                          {shownAssignees.map((assignee) => (
                            <span
                              key={assignee.id}
                              title={assignee.name}
                              aria-label={assignee.name}
                              className="fb-v2-mytasks-avatar"
                              data-tone={assigneeTone(assignee.id)}
                            >
                              {getInitials(assignee.name)}
                            </span>
                          ))}
                          {extraCount > 0 ? (
                            <span
                              title={task.assignedTo
                                .slice(3)
                                .map((assignee) => assignee.name)
                                .join(", ")}
                              aria-label={`${extraCount} more ${extraCount === 1 ? "assignee" : "assignees"}`}
                              className="fb-v2-mytasks-avatar"
                              data-tone="more"
                            >
                              +{extraCount}
                            </span>
                          ) : null}
                        </div>
                      )}
                    </td>
                    <td>{formatLastAccessed(task.updatedAt, now)}</td>
                    <td>
                      <span className="fb-v2-mytasks-status" data-tone={STATUS_TONE[task.status]}>
                        {taskListStatusLabel(task.status)}
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
            {Array.from({ length: fillerCount }, (_, i) => (
              <tr key={`filler-${i}`} data-filler="" aria-hidden="true">
                <td colSpan={6} />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
