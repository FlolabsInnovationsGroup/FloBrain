"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { fetchProjects, v2Keys } from "@/lib/v2-api";
import { AddGoalModal } from "./TimerModals";
import { GOAL_STATUS_LABEL, type TimerGoal, goalHours, goalProgress } from "./goals";

/**
 * Goals Overview. The backend has no goals API yet, so no goals are loaded: counters show 0 and the
 * list shows an empty state. Replace `goals` with a query once a goals endpoint exists.
 */
export function TimerGoalsView() {
  const [adding, setAdding] = useState(false);
  const projects = useQuery({
    queryKey: v2Keys.projects,
    queryFn: fetchProjects,
    enabled: adding,
  });
  const goals: TimerGoal[] = [];

  const asOf = new Date(2026, 9, 29).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

  const count = (status: TimerGoal["status"]) =>
    goals.filter((goal) => goal.status === status).length;
  const stats: [string, number][] = [
    ["ACTIVE GOALS", goals.filter((goal) => goal.status !== "completed").length],
    ["ON TRACK", count("on-track")],
    ["AT RISK", count("at-risk")],
    ["COMPLETED GOALS", count("completed")],
  ];

  return (
    <section
      className="fb-v2-timer-card fb-v2-timer-overview fb-v2-timer-goals-panel"
      aria-label="Goals overview"
    >
      <div className="fb-v2-timer-card-head">
        <span>Goals Overview</span>
        <span className="fb-v2-timer-goalhead">
          As of {asOf}
          <button
            type="button"
            className="fb-v2-timer-action fb-v2-timer-action-accent"
            onClick={() => setAdding(true)}
          >
            <Plus size={9} aria-hidden /> Add Goal
          </button>
        </span>
      </div>

      <div className="fb-v2-timer-stats">
        {stats.map(([label, value]) => (
          <div key={label} className="fb-v2-timer-stat">
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        ))}
      </div>

      {goals.length === 0 ? (
        <p className="fb-v2-timer-empty">No goals yet.</p>
      ) : (
        <ul className="fb-v2-timer-goals">
          {goals.map((goal) => {
            const progress = goalProgress(goal);
            return (
              <li key={goal.id} className="fb-v2-timer-goal">
                <div className="fb-v2-timer-goal-top">
                  <div>
                    <strong className="fb-v2-timer-goal-title">{goal.title}</strong>
                    <small>{goal.scope}</small>
                    <span className="fb-v2-timer-goal-label">TRACKED / TARGET</span>
                    <strong className="fb-v2-timer-goal-value">
                      {goalHours(goal.trackedHours)} / {goalHours(goal.targetHours)}
                    </strong>
                  </div>
                  <div className="fb-v2-timer-goal-side">
                    <span className="fb-v2-timer-badge">{GOAL_STATUS_LABEL[goal.status]}</span>
                    <span className="fb-v2-timer-goal-label">PROGRESS</span>
                    <strong className="fb-v2-timer-goal-value">{progress}%</strong>
                  </div>
                </div>
                <div
                  className="fb-v2-timer-goal-bar"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={progress}
                  aria-label={`${goal.title} progress`}
                >
                  <span style={{ width: `${progress}%` }} />
                </div>
                <div className="fb-v2-timer-goal-foot">
                  <span>{goal.dateLabel}</span>
                  <span>{goal.note}</span>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      {adding ? (
        <AddGoalModal projects={projects.data ?? []} onClose={() => setAdding(false)} />
      ) : null}
    </section>
  );
}
