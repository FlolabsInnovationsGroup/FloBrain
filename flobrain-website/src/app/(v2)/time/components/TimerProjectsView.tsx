"use client";

import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchProjects, fetchTasksAssignedToMe, v2Keys } from "@/lib/v2-api";
import { TimerAside } from "./TimerShell";
import { TIMER_REFERENCE_DATE, fetchEntries, formatDate, sumSeconds } from "./timeEntries";

const hoursLabel = (seconds: number) => `${(seconds / 3600).toFixed(1)}h`;

/** Projects Overview: totals and per-project hours for the reference month. */
export function TimerProjectsView() {
  const year = TIMER_REFERENCE_DATE.getFullYear();
  const month = TIMER_REFERENCE_DATE.getMonth();
  const from = formatDate(new Date(year, month, 1));
  const to = formatDate(new Date(year, month + 1, 0));

  const entries = useQuery({
    queryKey: ["v2", "time", "entries", from, to],
    queryFn: () => fetchEntries(from, to),
  });
  const projects = useQuery({ queryKey: v2Keys.projects, queryFn: fetchProjects });
  const tasks = useQuery({ queryKey: v2Keys.tasksAssignedToMe, queryFn: fetchTasksAssignedToMe });

  const secondsByProject = useMemo(() => {
    const map = new Map<number, number>();
    for (const entry of entries.data ?? []) {
      if (entry.project_id == null) continue;
      map.set(entry.project_id, (map.get(entry.project_id) ?? 0) + (entry.duration_seconds ?? 0));
    }
    return map;
  }, [entries.data]);

  const list = projects.data ?? [];
  const loading = entries.isPending || projects.isPending;
  const failed = entries.isError || projects.isError;

  const secondsFor = (id: number) => secondsByProject.get(id) ?? 0;
  const total = sumSeconds(entries.data ?? []);
  // `ui_status` is the V2 vocabulary; `status` holds stored values (todo, done, ...).
  const completedTasks = (tasks.data ?? []).filter((t) => t.ui_status === "completed").length;
  // Projects are on_track | at_risk | completed: "active" means not completed.
  const isCompleted = (status: string) => status.toLowerCase() === "completed";

  const cards = [
    ["TOTAL TRACKED HOURS", hoursLabel(total)],
    ["ACTIVE PROJECTS", String(list.filter((p) => !isCompleted(p.status)).length)],
    ["COMPLETED PROJECTS", String(list.filter((p) => isCompleted(p.status)).length)],
    ["COMPLETED TASKS", String(completedTasks)],
  ];

  return (
    <section
      className="fb-v2-timer-card fb-v2-timer-card-fill fb-v2-timer-projects fb-v2-timer-overview"
      aria-label="Projects overview"
    >
      <TimerAside pill="Quick View" />
      <div className="fb-v2-timer-card-head">
        <span>Projects Overview</span>
        <span>
          {new Date(year, month, 1).toLocaleDateString("en-US", {
            month: "short",
            year: "numeric",
          })}
        </span>
      </div>

      {failed ? (
        <p className="fb-v2-timer-error" role="alert">
          Unable to load your projects.
          <button
            type="button"
            className="fb-v2-timer-action fb-v2-timer-action-accent"
            onClick={() => {
              void entries.refetch();
              void projects.refetch();
            }}
          >
            Retry
          </button>
        </p>
      ) : (
        <>
          <div className="fb-v2-timer-stats">
            {cards.map(([label, value]) => (
              <div
                key={label}
                className={`fb-v2-timer-stat${loading ? " fb-v2-timer-skeleton" : ""}`}
              >
                <span>{label}</span>
                <strong>{loading ? "" : value}</strong>
              </div>
            ))}
          </div>

          <div className="fb-v2-timer-table fb-v2-timer-table-projects" role="table">
            <div className="fb-v2-timer-table-head" role="row">
              <span>PROJECT</span>
              <span>STATUS</span>
              <span>HOURS</span>
              <span>SHARE</span>
              <span>TASKS</span>
            </div>
            {!loading && list.length === 0 ? (
              <p className="fb-v2-timer-empty">No projects assigned to you yet.</p>
            ) : null}
            {list.map((item) => {
              const seconds = secondsFor(item.id);
              return (
                <div key={item.id} className="fb-v2-timer-table-row" role="row">
                  <span>
                    <strong>{item.name}</strong>
                    <small>{item.team}</small>
                  </span>
                  <span>
                    <span className="fb-v2-timer-badge">{item.status.toUpperCase()}</span>
                  </span>
                  <span>{hoursLabel(seconds)}</span>
                  <span>{total ? `${Math.round((seconds / total) * 100)}%` : "0%"}</span>
                  <span>—</span>
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
