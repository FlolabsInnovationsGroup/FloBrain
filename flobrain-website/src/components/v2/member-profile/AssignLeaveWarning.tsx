"use client";

import { AlertTriangle } from "lucide-react";

import { formatMonthDay } from "./mockData";
import type { LeavePeriod } from "./types";

export function AssignLeaveWarning({
  displayName,
  leave,
  onCancel,
  onConfirm,
}: {
  displayName: string;
  leave: LeavePeriod;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  return (
    <div className="mp-assign-warning" role="alertdialog" aria-labelledby="mp-assign-warning-title">
      <p id="mp-assign-warning-title" className="mp-assign-warning-title">
        <AlertTriangle size={14} aria-hidden="true" />
        {displayName} is on leave until {formatMonthDay(leave.until)}
      </p>
      <p className="mp-assign-warning-copy">
        They&apos;ll see the task when they&apos;re back. Pick a due date after{" "}
        {formatMonthDay(leave.until)}, or choose someone else.
      </p>
      <div className="mp-dialog-actions">
        <button type="button" className="mp-btn mp-btn-ghost" onClick={onCancel}>
          Cancel
        </button>
        <button type="button" className="mp-btn mp-btn-primary" onClick={onConfirm}>
          Assign anyway
        </button>
      </div>
    </div>
  );
}
