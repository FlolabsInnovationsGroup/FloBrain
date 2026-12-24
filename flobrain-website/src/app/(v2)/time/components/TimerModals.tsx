
"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";
import { CalendarDays, Check } from 'lucide-react';
import type { ProjectApi } from "@/lib/v2-api";
import {
  type TimeEntry,
  TIMER_REFERENCE_DATE,
  addDays,
  clockTime,
  formatClock,
  formatHoursMinutes,
  formatDate,
  createManualEntry,
} from "./timeEntries";

export function Modal({
  label,
  onClose,
  className,
  children,
}: {
  label: string;
  onClose: () => void;
  className?: string;
  children: ReactNode;
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fb-v2-timer-overlay">
      <div
        className={
          className
            ? `fb-v2-timer-modal ${className}`
            : "fb-v2-timer-modal"
        }
        role="dialog"
        aria-modal="true"
        aria-label={label}
      >
        {children}
      </div>
    </div>
  );
}

function longDate(date: Date) {
  return date.toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

/** "Entry saved" confirmation shown after Stop. */
export function StopSaveModal({
  entry,
  seconds,
  onClose,
}: {
  entry: TimeEntry;
  seconds: number;
  onClose: () => void;
}) {
  const day = new Date(`${entry.started_at.slice(0, 10)}T12:00:00`);

  const rows: [string, string][] = [
    ["Project", entry.project_name ?? entry.board_name ?? "No project"],
    [
      "Task",
      entry.task_title ??
        entry.task_label ??
        entry.description ??
        "Untitled task",
    ],
    ["Date", longDate(day)],
    [
      "Time",
      `${clockTime(entry.started_at)} – ${
        entry.stopped_at ? clockTime(entry.stopped_at) : ""
      }`,
    ],
    ["Duration", formatClock(seconds)],
  ];

  return (
    <Modal
      label="Entry saved"
      onClose={onClose}
      className="fb-v2-timer-modal-saved"
    >
      <div className="fb-v2-timer-saved">
        <span className="fb-v2-timer-check" aria-hidden>
          <Check size={24} />
        </span>
        <h2>Entry saved</h2>
        <p>Your time was added to History and the calendar.</p>
      </div>

      <dl className="fb-v2-timer-summary">
        {rows.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>

      <div className="fb-v2-timer-modal-actions">
        <Link
          href="/time/history"
          className="fb-v2-timer-action"
          onClick={onClose}
        >
          View in History
        </Link>

        <button
          type="button"
          className="fb-v2-timer-action fb-v2-timer-action-accent"
          onClick={onClose}
        >
          Done
        </button>
      </div>
    </Modal>
  );
}

const TIME_OPTIONS = Array.from({ length: 48 }, (_, index) => {
  const hours = Math.floor(index / 2);
  const minutes = index % 2 ? 30 : 0;

  const label = `${String(
    hours % 12 === 0 ? 12 : hours % 12
  ).padStart(2, "0")}:${String(minutes).padStart(2, "0")} ${
    hours < 12 ? "AM" : "PM"
  }`;

  return {
    value: index * 30,
    label,
  };
});

/** Log time form connected to the backend manual-entry endpoint. */
export function LogTimeModal({
  projects,
  onClose,
}: {
  projects: ProjectApi[];
  onClose: () => void;
}) {
  const dates = useMemo(
    () =>
      Array.from({ length: 31 }, (_, index) =>
        addDays(TIMER_REFERENCE_DATE, -index)
      ),
    []
  );

  const [start, setStart] = useState(9 * 60);
  const [end, setEnd] = useState(10 * 60 + 30);
  const [projectId, setProjectId] = useState("");
  const [taskLabel, setTaskLabel] = useState("");
  const [dateIndex, setDateIndex] = useState(0);
  const [description, setDescription] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const duration = Math.max(0, end - start) * 60;

  async function handleSave() {
    if (!taskLabel.trim()) {
      setError("Please enter a task.");
      return;
    }

    if (end <= start) {
      setError("End time must be later than start time.");
      return;
    }

    setSaving(true);
    setError("");

    try {
      await createManualEntry({
        task_label: taskLabel.trim(),
        description: description.trim() || undefined,
        project_id: projectId ? Number(projectId) : undefined,
        date: formatDate(dates[dateIndex]),
        start: `${String(Math.floor(start / 60)).padStart(
          2,
          "0"
        )}:${String(start % 60).padStart(2, "0")}`,
        end: `${String(Math.floor(end / 60)).padStart(
          2,
          "0"
        )}:${String(end % 60).padStart(2, "0")}`,
      });

      onClose();
    } catch (err) {
      console.error("Failed to save manual time entry:", err);
      setError("Could not save entry. Check the time and try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      label="Log time"
      onClose={onClose}
      className="fb-v2-timer-modal-log"
    >
      <h2 className="fb-v2-timer-modal-title">Log time</h2>

      <p className="fb-v2-timer-modal-sub">
        Add time you did not track with the timer.
      </p>

      <label className="fb-v2-timer-field">
        <span>Project</span>
        <select
          value={projectId}
          onChange={(event) => setProjectId(event.target.value)}
        >
          <option value="">Select an assigned project</option>

          {projects.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>

      <label className="fb-v2-timer-field">
        <span>Task</span>
        <input
          type="text"
          placeholder="What did you work on?"
          value={taskLabel}
          onChange={(event) => setTaskLabel(event.target.value)}
        />
      </label>

      <label className="fb-v2-timer-field">
        <span>Date</span>
        <select
          value={dateIndex}
          onChange={(event) => setDateIndex(Number(event.target.value))}
        >
          {dates.map((date, index) => (
            <option key={date.toISOString()} value={index}>
              {longDate(date)}
            </option>
          ))}
        </select>
      </label>

      <div className="fb-v2-timer-field-row">
        <label className="fb-v2-timer-field">
          <span>Start time</span>
          <select
            value={start}
            onChange={(event) => setStart(Number(event.target.value))}
          >
            {TIME_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label className="fb-v2-timer-field">
          <span>End time</span>
          <select
            value={end}
            onChange={(event) => setEnd(Number(event.target.value))}
          >
            {TIME_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <p className="fb-v2-timer-duration">
        <span>Duration</span>
        <span>{formatHoursMinutes(duration)}</span>
      </p>

      <label className="fb-v2-timer-field">
        <span>Note (optional)</span>
        <textarea
          rows={2}
          placeholder="Add a note"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
        />
      </label>

      <p className="fb-v2-timer-hint">
        Entries cannot overlap with time you already logged.
      </p>

      {error && (
        <p className="fb-v2-timer-hint" role="alert">
          {error}
        </p>
      )}

      <div className="fb-v2-timer-modal-actions">
        <button
          type="button"
          className="fb-v2-timer-action"
          onClick={onClose}
          disabled={saving}
        >
          Cancel
        </button>

        <button
          type="button"
          className="fb-v2-timer-action fb-v2-timer-action-accent"
          onClick={handleSave}
          disabled={saving || end <= start || !taskLabel.trim()}
        >
          {saving ? "Saving..." : "Save entry"}
        </button>
      </div>
    </Modal>
  );
}

/** Add Goal form. Goal creation is not connected to the backend yet. */
export function AddGoalModal({
  projects,
  onClose,
}: {
  projects: ProjectApi[];
  onClose: () => void;
}) {
  return (
    <Modal
      label="Add goal"
      onClose={onClose}
      className="fb-v2-timer-modal-goal"
    >
      <p className="fb-v2-timer-modal-sub fb-v2-timer-modal-sub-light">
        Set your target and schedule
      </p>

      <label className="fb-v2-timer-field">
        <span>Goal name</span>
        <input type="text" placeholder="Enter goal name" />
      </label>

      <label className="fb-v2-timer-field">
        <span>Linked project</span>
        <select defaultValue="">
          <option value="">All projects</option>

          {projects.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </select>
      </label>

      <label className="fb-v2-timer-field">
        <span>Target time (hours)</span>
        <input type="number" min={0} defaultValue={0} />
      </label>

      <label className="fb-v2-timer-field">
        <span>Deadline / recurring period</span>
        <span className="fb-v2-timer-datefield">
          <input
            type="text"
            placeholder="Select date or period"
            aria-label="Deadline or recurring period"
            onFocus={(event) => {
              event.currentTarget.type = "date";
            }}
            onBlur={(event) => {
              if (!event.currentTarget.value) {
                event.currentTarget.type = "text";
              }
            }}
          />
          <CalendarDays size={9} aria-hidden />
        </span>
      </label>

      <div className="fb-v2-timer-modal-actions fb-v2-timer-modal-actions-wide">
        <button
          type="button"
          className="fb-v2-timer-action"
          onClick={onClose}
        >
          Cancel
        </button>

        <button
          type="button"
          className="fb-v2-timer-action fb-v2-timer-action-accent"
          disabled
          title="Saving goals needs a backend endpoint that does not exist yet"
        >
          Add Goal
        </button>
      </div>
    </Modal>
  );
}


