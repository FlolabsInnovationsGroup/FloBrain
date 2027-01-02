"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { cn } from "@/lib/utils";

import { getLeaveFormValues, leaveFromForm, validateLeaveForm } from "./mockData";
import type { DueTask, LeaveFormErrors, LeaveFormValues, LeavePeriod } from "./types";

export function LeaveDatesDialog({
  leave,
  dueWhileAway,
  initialValues,
  initialErrors,
  onCancel,
  onSave,
}: {
  leave: LeavePeriod | null;
  dueWhileAway: DueTask[];
  initialValues?: LeaveFormValues;
  initialErrors?: LeaveFormErrors;
  onCancel: () => void;
  onSave: (leave: LeavePeriod) => void;
}) {
  const titleId = useId();
  const [values, setValues] = useState<LeaveFormValues>(
    () => initialValues ?? getLeaveFormValues(leave)
  );
  const [errors, setErrors] = useState<LeaveFormErrors>(initialErrors ?? {});
  const datesValid = Object.keys(validateLeaveForm(values)).length === 0;

  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") onCancel();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onCancel]);

  function updateField<K extends keyof LeaveFormValues>(field: K, value: LeaveFormValues[K]) {
    const next = { ...values, [field]: value };
    setValues(next);
    if (errors[field as "from" | "until"] || errors.until) {
      setErrors(validateLeaveForm(next));
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors = validateLeaveForm(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    const nextLeave = leaveFromForm(values);
    if (nextLeave) onSave(nextLeave);
  }

  return (
    <div className="mp-dialog-backdrop">
      <div className="mp-dialog" role="dialog" aria-modal="true" aria-labelledby={titleId}>
        <h2 id={titleId} className="mp-dialog-title">
          Set leave
        </h2>
        <p className="mp-dialog-copy">
          Your team sees you as On leave between these dates. You go back to Online after the end
          date.
        </p>

        <form onSubmit={handleSubmit} noValidate>
          <div className="mp-leave-dates">
            <div className="mp-field">
              <label className="mp-field-label" htmlFor="mp-leave-from">
                From
              </label>
              <input
                id="mp-leave-from"
                className={cn("mp-input", errors.from && "mp-input-invalid")}
                value={values.from}
                aria-invalid={errors.from ? "true" : undefined}
                onChange={(event) => updateField("from", event.target.value)}
              />
              {errors.from ? (
                <p className="mp-field-error" role="alert">
                  {errors.from}
                </p>
              ) : null}
            </div>
            <div className="mp-field">
              <label className="mp-field-label" htmlFor="mp-leave-until">
                Until
              </label>
              <input
                id="mp-leave-until"
                className={cn("mp-input", errors.until && "mp-input-invalid")}
                value={values.until}
                aria-invalid={errors.until ? "true" : undefined}
                aria-describedby={errors.until ? "mp-leave-until-error" : undefined}
                onChange={(event) => updateField("until", event.target.value)}
              />
              {errors.until ? (
                <p className="mp-field-error" id="mp-leave-until-error" role="alert">
                  {errors.until}
                </p>
              ) : null}
            </div>
          </div>

          <div className="mp-field">
            <label className="mp-field-label" htmlFor="mp-leave-note">
              Note for your team (optional)
            </label>
            <textarea
              id="mp-leave-note"
              className="mp-input mp-textarea"
              rows={3}
              value={values.note}
              onChange={(event) => updateField("note", event.target.value)}
            />
          </div>

          {datesValid && dueWhileAway.length > 0 ? (
            <div className="mp-due-away">
              <p className="mp-field-label">Due while you&apos;re away</p>
              <ul>
                {dueWhileAway.map((task) => (
                  <li key={task.id}>
                    <span>{task.title}</span>
                    <span>{task.dueLabel}</span>
                  </li>
                ))}
              </ul>
              <p className="mp-due-away-helper">
                Your team leads see these too, so they can reassign them.
              </p>
            </div>
          ) : null}

          <div className="mp-dialog-actions">
            <button type="button" className="mp-btn mp-btn-ghost" onClick={onCancel}>
              Cancel
            </button>
            <button type="submit" className="mp-btn mp-btn-primary">
              Set leave
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
