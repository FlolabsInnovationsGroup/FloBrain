"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays } from "lucide-react";
import { fetchProjects, fetchTasksAssignedToMe, v2Keys } from "@/lib/v2-api";
import { Modal } from "./TimerModals";
import {
  GOALS_KEY,
  type GoalPayload,
  type TimerGoal,
  createGoal,
  deleteGoal,
  goalError,
  updateGoal,
} from "./goals";

// Goals run on UTC days, like the other Timer screens (see clockTime).
const utcToday = () => new Date().toISOString().slice(0, 10);

/** Shows its placeholder until it is focused or filled, as in the Figma dialog. */
function DateField({
  label,
  value,
  min,
  onChange,
}: {
  label: string;
  value: string;
  min?: string;
  onChange: (value: string) => void;
}) {
  const [focused, setFocused] = useState(false);
  return (
    <label className="fb-v2-timer-field">
      <span>{label}</span>
      <span className="fb-v2-timer-datefield">
        <input
          type={focused || value ? "date" : "text"}
          placeholder="Select date"
          aria-label={label}
          required
          min={min}
          value={value}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onChange={(event) => onChange(event.target.value)}
        />
        <CalendarDays size={9} aria-hidden />
      </span>
    </label>
  );
}

const linkOf = (goal?: TimerGoal) => {
  if (goal?.project_id) return `project:${goal.project_id}`;
  if (goal?.task_id) return `task:${goal.task_id}`;
  return "";
};

/** Adds the goal's current link, which may no longer be in the user's own lists. */
function withCurrent(
  options: { id: number; name: string }[],
  id: number | null | undefined,
  name: string | null | undefined
) {
  if (!id || options.some((option) => option.id === id)) return options;
  return [...options, { id, name: name ?? "" }];
}

/** "Add Goal" form; with `goal` it edits that goal instead. */
export function GoalModal({ goal, onClose }: { goal?: TimerGoal; onClose: () => void }) {
  const queryClient = useQueryClient();
  const projects = useQuery({ queryKey: v2Keys.projects, queryFn: fetchProjects });
  const tasks = useQuery({
    queryKey: v2Keys.tasksAssignedToMe,
    queryFn: fetchTasksAssignedToMe,
  });

  const [title, setTitle] = useState(goal?.title ?? "");
  const [link, setLink] = useState(linkOf(goal));
  const [hours, setHours] = useState(goal ? String(goal.target_hours) : "");
  const [start, setStart] = useState(goal?.start_date ?? utcToday());
  const [end, setEnd] = useState(goal?.end_date ?? "");
  const [note, setNote] = useState(goal?.note ?? "");

  const save = useMutation({
    mutationFn: (payload: GoalPayload) =>
      goal ? updateGoal(goal.id, payload) : createGoal(payload),
    // Also after an error: the goal may have been deleted elsewhere.
    onSettled: () => queryClient.invalidateQueries({ queryKey: GOALS_KEY }),
  });

  const projectOptions = withCurrent(
    (projects.data ?? []).map(({ id, name }) => ({ id, name })),
    goal?.project_id,
    goal?.project_name
  );
  const taskOptions = withCurrent(
    (tasks.data ?? []).map((task) => ({
      id: Number(task.id),
      name: task.title,
    })),
    goal?.task_id,
    goal?.task_title
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    const payload: GoalPayload = {
      title: title.trim(),
      scope: "general",
      target_hours: Number(hours),
      start_date: start,
      end_date: end,
      note: note.trim(),
    };
    const [kind, id] = link.split(":");
    if (kind === "project" || kind === "task") {
      payload.scope = kind;
      // An unchanged link is not sent, so a goal stays editable after its
      // owner loses access to the project or task.
      if (link !== linkOf(goal)) payload[`${kind}_id`] = Number(id);
    }
    // Passed here, not to useMutation, so a save that finishes after this dialog
    // was closed cannot close the next one.
    save.mutate(payload, { onSuccess: onClose });
  }

  const action = goal ? "Save Goal" : "Add Goal";

  return (
    <Modal
      label={goal ? "Edit goal" : "Add goal"}
      onClose={onClose}
      className="fb-v2-timer-modal-goal"
    >
      <form onSubmit={submit}>
        <p className="fb-v2-timer-modal-sub fb-v2-timer-modal-sub-light">
          Set your target and schedule
        </p>
        <label className="fb-v2-timer-field">
          <span>Goal name</span>
          <input
            type="text"
            placeholder="Enter goal name"
            required
            maxLength={120}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label className="fb-v2-timer-field">
          <span>Linked project or task</span>
          <select value={link} onChange={(event) => setLink(event.target.value)}>
            <option value="">All projects</option>
            {projectOptions.length > 0 ? (
              <optgroup label="Projects">
                {projectOptions.map((option) => (
                  <option key={option.id} value={`project:${option.id}`}>
                    {option.name}
                  </option>
                ))}
              </optgroup>
            ) : null}
            {taskOptions.length > 0 ? (
              <optgroup label="My tasks">
                {taskOptions.map((option) => (
                  <option key={option.id} value={`task:${option.id}`}>
                    {option.name}
                  </option>
                ))}
              </optgroup>
            ) : null}
          </select>
        </label>
        {projects.isPending || tasks.isPending ? (
          <p className="fb-v2-timer-modal-sub">Loading your projects and tasks...</p>
        ) : projects.isError || tasks.isError ? (
          <p className="fb-v2-timer-error" role="alert">
            Unable to load all of your projects and tasks.
          </p>
        ) : null}
        <label className="fb-v2-timer-field">
          <span>Target time (hours)</span>
          <input
            type="number"
            placeholder="0"
            required
            min={0.01}
            max={1000}
            step={0.01}
            value={hours}
            onChange={(event) => setHours(event.target.value)}
          />
        </label>
        <div className="fb-v2-timer-field-row">
          <DateField label="Start date" value={start} onChange={setStart} />
          <DateField label="Deadline" value={end} min={start} onChange={setEnd} />
        </div>
        <label className="fb-v2-timer-field">
          <span>Note (optional)</span>
          <input
            type="text"
            placeholder="Add a note"
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
        </label>
        {save.isError ? (
          <p className="fb-v2-timer-error" role="alert">
            {goalError(save.error, "Unable to save the goal.")}
          </p>
        ) : null}
        <div className="fb-v2-timer-modal-actions fb-v2-timer-modal-actions-wide">
          <button type="button" className="fb-v2-timer-action" onClick={onClose}>
            Cancel
          </button>
          <button
            type="submit"
            className="fb-v2-timer-action fb-v2-timer-action-accent"
            disabled={save.isPending}
          >
            {save.isPending ? "Saving..." : action}
          </button>
        </div>
      </form>
    </Modal>
  );
}

export function DeleteGoalModal({ goal, onClose }: { goal: TimerGoal; onClose: () => void }) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: () => deleteGoal(goal.id),
    // Also after an error: the goal may have been deleted elsewhere.
    onSettled: () => queryClient.invalidateQueries({ queryKey: GOALS_KEY }),
  });

  return (
    <Modal label="Delete goal" onClose={onClose} className="fb-v2-timer-modal-goal">
      <h2 className="fb-v2-timer-modal-title">Delete goal</h2>
      <p className="fb-v2-timer-modal-sub">Delete “{goal.title}”? Your tracked time is kept.</p>
      {remove.isError ? (
        <p className="fb-v2-timer-error" role="alert">
          {goalError(remove.error, "Unable to delete the goal.")}
        </p>
      ) : null}
      <div className="fb-v2-timer-modal-actions fb-v2-timer-modal-actions-wide">
        <button type="button" className="fb-v2-timer-action" onClick={onClose}>
          Cancel
        </button>
        <button
          type="button"
          className="fb-v2-timer-action fb-v2-timer-action-accent"
          disabled={remove.isPending}
          onClick={() => remove.mutate(undefined, { onSuccess: onClose })}
        >
          {remove.isPending ? "Deleting..." : "Delete Goal"}
        </button>
      </div>
    </Modal>
  );
}
