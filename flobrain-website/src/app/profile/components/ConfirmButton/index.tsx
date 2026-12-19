"use client";

import { useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { settingsBtnDestructive, settingsBtnDestructiveOutline, settingsBtnSecondary } from "../settings-styles";

/** Destructive action that asks "Are you sure?" inline before running. */
export function ConfirmButton({
  label,
  confirmLabel = "Delete",
  question,
  busy = false,
  onConfirm,
  icon,
  ariaLabel,
}: {
  label: string;
  confirmLabel?: string;
  question: string;
  busy?: boolean;
  onConfirm: () => void;
  icon?: ReactNode;
  ariaLabel?: string;
}) {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button
        type="button"
        aria-label={ariaLabel}
        className={cn("flex items-center gap-1.5 px-3 py-1.5 text-xs", settingsBtnDestructiveOutline)}
        onClick={() => setAsking(true)}
      >
        {icon}
        {label}
      </button>
    );
  }

  return (
    <span role="group" aria-label={question} className="flex flex-wrap items-center gap-2 text-xs">
      <span className="text-[var(--fb-brain-text-muted)]">{question}</span>
      <button
        type="button"
        className={cn("px-3 py-1.5 text-xs", settingsBtnSecondary)}
        disabled={busy}
        onClick={() => setAsking(false)}
      >
        Cancel
      </button>
      <button
        type="button"
        className={cn("px-3 py-1.5 text-xs", settingsBtnDestructive)}
        disabled={busy}
        onClick={onConfirm}
      >
        {busy ? "Working…" : confirmLabel}
      </button>
    </span>
  );
}

export function SettingsError({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="text-sm text-[var(--fb-brain-error)]">
      {children}
    </p>
  );
}

export function SettingsNotice({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="text-sm text-[var(--fb-brain-success)]">
      {children}
    </p>
  );
}
