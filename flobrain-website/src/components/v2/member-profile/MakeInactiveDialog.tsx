"use client";

import { useEffect, useId, useState } from "react";

import { cn } from "@/lib/utils";

import { INACTIVE_REASONS } from "./mockData";
import { AlertBanner } from "./primitives";
import type { InactiveReason } from "./types";

export function MakeInactiveDialog({
  fullName,
  displayName,
  errorMessage,
  onCancel,
  onConfirm,
}: {
  fullName: string;
  displayName: string;
  errorMessage?: string | null;
  onCancel: () => void;
  onConfirm: (reason: InactiveReason) => void;
}) {
  const titleId = useId();
  const [reason, setReason] = useState<InactiveReason>("Graduated");

  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") onCancel();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onCancel]);

  return (
    <div className="mp-dialog-backdrop">
      <div
        className="mp-dialog mp-dialog-wide"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
      >
        {errorMessage ? <AlertBanner>{errorMessage}</AlertBanner> : null}

        <h2 id={titleId} className="mp-dialog-title">
          Make {fullName} inactive?
        </h2>
        <p className="mp-dialog-copy">
          Only team leads and admins can do this. You can make {displayName} active again later.
        </p>

        <fieldset className="mp-reason-list">
          <legend className="mp-field-label">Reason</legend>
          {INACTIVE_REASONS.map((option) => (
            <label
              key={option.value}
              className={cn(
                "mp-reason-option",
                reason === option.value && "mp-reason-option-selected"
              )}
            >
              <input
                type="radio"
                name="mp-inactive-reason"
                value={option.value}
                checked={reason === option.value}
                onChange={() => setReason(option.value)}
              />
              <span>
                <span className="mp-reason-title">{option.value}</span>
                <span className="mp-reason-description">{option.description}</span>
              </span>
            </label>
          ))}
        </fieldset>

        <div className="mp-what-changes">
          <p className="mp-field-label">What changes</p>
          <ul>
            <li>No one can assign {displayName} new tasks.</li>
            <li>No new one-on-one messages with {displayName}.</li>
            <li>{displayName}&apos;s availability is hidden.</li>
            <li>Past tasks and messages stay available to read.</li>
          </ul>
        </div>

        <div className="mp-dialog-actions">
          <button type="button" className="mp-btn mp-btn-ghost" onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="mp-btn mp-btn-danger" onClick={() => onConfirm(reason)}>
            {errorMessage ? "Try again" : "Make inactive"}
          </button>
        </div>
      </div>
    </div>
  );
}
