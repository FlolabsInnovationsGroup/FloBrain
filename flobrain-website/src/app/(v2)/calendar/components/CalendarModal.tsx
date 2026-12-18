"use client";

import { useId } from "react";
import type { FormEvent, ReactNode } from "react";
import { X } from "lucide-react";

type CalendarModalProps = {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  /** Wraps the body in a <form> when given. */
  onSubmit?: (event: FormEvent<HTMLFormElement>) => void;
  maxWidth?: string;
};

/** Overlay dialog used by the calendar and meetings pages. */
export function CalendarModal({ title, onClose, children, footer, onSubmit, maxWidth = "460px" }: CalendarModalProps) {
  const titleId = useId();
  const panelClass = "flex max-h-[90vh] w-full flex-col overflow-hidden rounded-lg border shadow-2xl";
  const panelStyle = {
    maxWidth,
    background: "var(--fb-v2-surface-raised)",
    borderColor: "var(--fb-v2-border)",
    color: "var(--fb-v2-text)",
  };

  const content = (
    <>
      <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: "var(--fb-v2-border)" }}>
        <h2 id={titleId} className="min-w-0 truncate text-base font-semibold">
          {title}
        </h2>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="cursor-pointer rounded-md p-1 transition-all duration-200 hover:bg-[var(--fb-v2-accent-subtle)] active:scale-95"
        >
          <X size={19} />
        </button>
      </div>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">{children}</div>
      {footer && <div className="flex items-center justify-between gap-2 px-4 pb-4 pt-1">{footer}</div>}
    </>
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ background: "var(--fb-v2-overlay)" }}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    >
      {onSubmit ? (
        <form role="dialog" aria-modal="true" aria-labelledby={titleId} onSubmit={onSubmit} noValidate className={panelClass} style={panelStyle}>
          {content}
        </form>
      ) : (
        <div role="dialog" aria-modal="true" aria-labelledby={titleId} className={panelClass} style={panelStyle}>
          {content}
        </div>
      )}
    </div>
  );
}

/** Small inline status message (error / success / info). */
export function InlineMessage({ tone, children }: { tone: "error" | "success" | "info"; children: ReactNode }) {
  const color = tone === "error" ? "var(--fb-v2-error)" : tone === "success" ? "var(--fb-v2-success)" : "var(--fb-v2-text-muted)";
  const background =
    tone === "error" ? "var(--fb-v2-error-subtle)" : tone === "success" ? "var(--fb-v2-success-subtle)" : "var(--fb-v2-accent-subtle)";
  return (
    <p role={tone === "error" ? "alert" : "status"} className="rounded-md px-3 py-2 text-xs" style={{ color, background }}>
      {children}
    </p>
  );
}
