"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import StatusBadge from "../StatusBadge";
import { taskListStatusLabel } from "@/lib/taskDisplay";
import type { Task } from "@/types/task";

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

const ASSIGNEE_COLORS = [
  "bg-[var(--fb-v2-accent)]",
  "bg-[var(--fb-v2-success)]",
  "bg-[var(--fb-v2-warning)]",
  "bg-[var(--fb-v2-error)]",
  "bg-[var(--fb-v2-inactive)]",
] as const;

const TABLE_BG = "bg-[#17191f]";
const TABLE_RING = "ring-[#17191f]";

function FilterSelect({ label, value, options, allLabel, onChange }: FilterSelectProps) {
  return (
    <label className="relative inline-flex items-center text-[13px] text-gray-400">
      <select
        aria-label={`Filter by ${label.toLowerCase()}`}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="h-9 min-w-[160px] appearance-none rounded-[5px] border border-white/10 bg-[#202127] py-1.5 pl-3 pr-8 text-[13px] text-gray-200 outline-none transition-colors hover:border-white/20 focus-visible:border-blue-500 focus-visible:ring-2 focus-visible:ring-blue-500/20 [&>option]:bg-[#202127] [&>option]:text-gray-200"
      >
        <option value="all">{allLabel}</option>
        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>

      <ChevronDown
        className="pointer-events-none absolute right-2.5 text-gray-400"
        size={14}
        strokeWidth={2}
        aria-hidden="true"
      />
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

function assigneeColor(id: string): string {
  let hash = 0;

  for (const character of id) {
    hash = (hash * 31 + character.charCodeAt(0)) >>> 0;
  }

  return ASSIGNEE_COLORS[hash % ASSIGNEE_COLORS.length];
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

export function MyTasksScreen({ tasks = [], now = new Date() }: MyTasksScreenProps) {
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

  return (
    <main className="flex h-full w-full flex-col">
      <div className="w-full">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-[13px] text-gray-400">{visibleTasks.length} tasks</p>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <FilterSelect
              label="Teams"
              allLabel="All teams"
              value={teamFilter}
              options={teamOptions}
              onChange={setTeamFilter}
            />

            <FilterSelect
              label="Projects"
              allLabel="All projects"
              value={projectFilter}
              options={projectOptions}
              onChange={setProjectFilter}
            />
          </div>
        </div>

        <div className={`overflow-x-auto rounded-[5px] border border-white/10 ${TABLE_BG}`}>
          <table className="w-full table-fixed border-collapse text-left text-[13px]">
            <caption className="sr-only">My tasks, filtered by team and project</caption>

            <colgroup>
              <col className="w-[26%]" />
              <col className="w-[14%]" />
              <col className="w-[15%]" />
              <col className="w-[15%]" />
              <col className="w-[14%]" />
              <col className="w-[16%]" />
            </colgroup>

            <thead className="bg-[#22242b] text-[11px] font-medium uppercase tracking-wide text-gray-400">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  Task
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Team
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Project
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Assignee
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Last accessed
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Status
                </th>
              </tr>
            </thead>

            <tbody className="divide-y divide-white/10">
              {visibleTasks.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-gray-400">
                    {tasks.length === 0
                      ? "No tasks yet. Tasks assigned to you or created by you show up here."
                      : "No tasks match these filters."}
                  </td>
                </tr>
              ) : (
                visibleTasks.map((task) => {
                  const shownAssignees = task.assignedTo.slice(0, 3);
                  const extraCount = task.assignedTo.length - shownAssignees.length;

                  return (
                    <tr key={task.id} className="transition-colors hover:bg-[#22242b]">
                      <td className="break-words px-4 py-3 font-medium text-gray-100">
                        <Link
                          href={`/tasks/${task.id}`}
                          className="underline-offset-4 transition-colors hover:text-[var(--fb-v2-accent)] hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]"
                        >
                          {task.title}
                        </Link>
                      </td>

                      <td className="break-words px-4 py-3 text-gray-400">{task.team.name}</td>

                      <td className="break-words px-4 py-3 text-gray-400">{task.project.name}</td>

                      <td className="px-4 py-3">
                        <div className="-space-x-2 flex items-center">
                          {task.assignedTo.length === 0 ? (
                            <span className="text-gray-500">—</span>
                          ) : (
                            <>
                              {shownAssignees.map((assignee) => (
                                <span
                                  key={assignee.id}
                                  title={assignee.name}
                                  aria-label={assignee.name}
                                  className={`relative flex size-7 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold text-white ring-2 ${TABLE_RING} ${assigneeColor(assignee.id)}`}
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
                                  className={`relative flex size-7 shrink-0 items-center justify-center rounded-full bg-[#292c34] text-[10px] font-semibold text-gray-300 ring-2 ${TABLE_RING}`}
                                >
                                  +{extraCount}
                                </span>
                              ) : null}
                            </>
                          )}
                        </div>
                      </td>

                      <td className="whitespace-nowrap px-4 py-3 text-gray-400">
                        {formatLastAccessed(task.updatedAt, now)}
                      </td>

                      <td className="whitespace-nowrap px-4 py-3">
                        <StatusBadge
                          variant={task.status}
                          label={taskListStatusLabel(task.status)}
                        />
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}
