"use client";

import { NoPermissionState } from "@/components/states";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";

/** Pulse placeholders while a leadership screen loads. */
export function LoadingBlock({ label, rows = 3 }: { label: string; rows?: number }) {
  return (
    <div role="status" aria-label={label} className="space-y-3">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, index) => (
        <div
          key={index}
          aria-hidden="true"
          className="h-24 animate-pulse rounded-md bg-[var(--fb-v2-surface-raised)]"
        />
      ))}
    </div>
  );
}

type ErrorBlockProps = {
  error: unknown;
  onRetry: () => void;
  /** Shown when the API answers 403. */
  noPermission: { title: string; description: string };
};

/** 403 → friendly no-permission state; anything else → message + retry. */
export function ErrorBlock({ error, onRetry, noPermission }: ErrorBlockProps) {
  if (apiErrorStatus(error) === 403) {
    return <NoPermissionState title={noPermission.title} description={noPermission.description} />;
  }
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-md border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-4"
    >
      <p className="text-sm text-[var(--fb-v2-error)]">{apiErrorMessage(error)}</p>
      <button type="button" className="fb-v2-btn-ghost" onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}

export const LEAD_ONLY = {
  title: "Team leads only",
  description:
    "This page shows numbers for the teams you lead. Ask an admin to make you a team lead if you need access.",
};
