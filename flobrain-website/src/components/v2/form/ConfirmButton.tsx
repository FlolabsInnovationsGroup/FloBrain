"use client";

import { useState, type ReactNode } from "react";

import "./form.css";

type ConfirmButtonProps = {
  /** Visible label of the first button, e.g. "Remove". */
  children: ReactNode;
  /** Accessible name of the first button, e.g. "Remove Ben from the team". */
  label: string;
  /** Question shown before the action runs. */
  question: string;
  confirmLabel?: string;
  onConfirm: () => void;
  disabled?: boolean;
  className?: string;
};

/** Two-step destructive button: the action only runs after "Yes". */
export function ConfirmButton({
  children,
  label,
  question,
  confirmLabel = "Yes, delete",
  onConfirm,
  disabled,
  className,
}: ConfirmButtonProps) {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button
        type="button"
        className={className ?? "fb-v2-confirm-trigger"}
        aria-label={label}
        disabled={disabled}
        onClick={() => setAsking(true)}
      >
        {children}
      </button>
    );
  }

  return (
    <span role="group" aria-label={question} className="fb-v2-confirm">
      <span className="fb-v2-confirm-question">{question}</span>
      <button
        type="button"
        className="fb-v2-confirm-yes"
        disabled={disabled}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
      >
        {confirmLabel}
      </button>
      <button type="button" className="fb-v2-confirm-no" onClick={() => setAsking(false)}>
        Cancel
      </button>
    </span>
  );
}
