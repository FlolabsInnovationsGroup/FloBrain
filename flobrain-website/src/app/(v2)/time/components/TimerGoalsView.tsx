"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { formatIsoDate } from "@/lib/v2-api";
import { DeleteGoalModal, GoalModal } from "./GoalModals";
import {
  GOALS_KEY,
  GOAL_STATUS_LABEL,
  type TimerGoal,
  fetchGoals,
  goalHours,
  goalLink,
} from "./goals";

type Dialog = { kind: "add" } | { kind: "edit" | "delete"; goal: TimerGoal } | null;

function GoalCard({
  goal,
  onEdit,
  onDelete,
}: {
  goal: TimerGoal;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const filled = Math.min(100, goal.percent);
  return (
    <li className="fb-v2-timer-goal">
      <div className="fb-v2-timer-goal-top">
        <div>
          <strong className="fb-v2-timer-goal-title">{goal.title}</strong>
          <small>{goalLink(goal)}</small>
          <span className="fb-v2-timer-goal-label">TRACKED / TARGET</span>
          <strong className="fb-v2-timer-goal-value">
            {goalHours(goal.tracked_hours)} / {goalHours(goal.target_hours)}
          </strong>
        </div>
        <div className="fb-v2-timer-goal-side">
          <span className="fb-v2-timer-goal-tools">
            <button type="button" aria-label={`Edit ${goal.title}`} onClick={onEdit}>
              <Pencil size={12} aria-hidden />
            </button>
            <button type="button" aria-label={`Delete ${goal.title}`} onClick={onDelete}>
              <Trash2 size={12} aria-hidden />
            </button>
            <span className="fb-v2-timer-badge">{GOAL_STATUS_LABEL[goal.status]}</span>
          </span>
          <span className="fb-v2-timer-goal-label">PROGRESS</span>
          <strong className="fb-v2-timer-goal-value">{Math.floor(goal.percent)}%</strong>
        </div>
      </div>
      <div
        className="fb-v2-timer-goal-bar"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.floor(filled)}
        aria-label={`${goal.title} progress`}
      >
        <span style={{ width: `${filled}%` }} />
      </div>
      <div className="fb-v2-timer-goal-foot">
        <span>Deadline · {formatIsoDate(goal.end_date)}</span>
        <span>{goal.note}</span>
      </div>
    </li>
  );
}

/** Goals Overview: the signed-in user's goals with their progress. */
export function TimerGoalsView() {
  const [dialog, setDialog] = useState<Dialog>(null);
  const query = useQuery({ queryKey: GOALS_KEY, queryFn: fetchGoals });
  const goals = query.data ?? [];
  const close = () => setDialog(null);

  const asOf = new Date().toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

  const count = (status: TimerGoal["status"]) =>
    goals.filter((goal) => goal.status === status).length;
  const stats: [string, number][] = [
    ["ACTIVE GOALS", goals.length - count("completed")],
    ["ON TRACK", count("on_track")],
    ["AT RISK", count("at_risk")],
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
          <span suppressHydrationWarning>As of {asOf}</span>
          <button
            type="button"
            className="fb-v2-timer-action fb-v2-timer-action-accent"
            onClick={() => setDialog({ kind: "add" })}
          >
            <Plus size={9} aria-hidden /> Add Goal
          </button>
        </span>
      </div>

      <div className="fb-v2-timer-stats">
        {stats.map(([label, value]) => (
          <div key={label} className="fb-v2-timer-stat">
            <span>{label}</span>
            <strong>{query.data ? value : "–"}</strong>
          </div>
        ))}
      </div>

      {query.isPending ? (
        <p className="fb-v2-timer-empty">Loading goals...</p>
      ) : query.isError && !query.data ? (
        <p className="fb-v2-timer-error" role="alert">
          Unable to load your goals.
        </p>
      ) : goals.length === 0 ? (
        <p className="fb-v2-timer-empty">No goals yet.</p>
      ) : (
        <ul className="fb-v2-timer-goals">
          {goals.map((goal) => (
            <GoalCard
              key={goal.id}
              goal={goal}
              onEdit={() => setDialog({ kind: "edit", goal })}
              onDelete={() => setDialog({ kind: "delete", goal })}
            />
          ))}
        </ul>
      )}

      {dialog?.kind === "add" ? <GoalModal onClose={close} /> : null}
      {dialog?.kind === "edit" ? <GoalModal goal={dialog.goal} onClose={close} /> : null}
      {dialog?.kind === "delete" ? <DeleteGoalModal goal={dialog.goal} onClose={close} /> : null}
    </section>
  );
}
