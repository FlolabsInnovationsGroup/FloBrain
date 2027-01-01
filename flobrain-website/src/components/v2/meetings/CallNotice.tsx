import type { ReactNode } from "react";

export type CallNoticeItem = {
  id: string;
  message: string;
  /** Errors interrupt a screen reader; the rest wait their turn. */
  tone?: "error" | "info";
  action?: { label: string; onClick: () => void; disabled?: boolean };
  onDismiss?: () => void;
};

/** Messages about the call, shown over the stage. The parent must be positioned. */
export function CallNotices({ notices }: { notices: readonly CallNoticeItem[] }) {
  if (notices.length === 0) return null;
  return (
    <div className="absolute inset-x-4 bottom-4 z-10 flex flex-col items-center gap-2">
      {notices.map((notice) => (
        <div
          key={notice.id}
          role={notice.tone === "error" ? "alert" : "status"}
          className="flex max-w-xl items-center gap-3 rounded-lg border border-[var(--fb-v2-border)] bg-[var(--fb-v2-surface)] px-4 py-2.5 text-left text-xs text-[var(--fb-v2-text)] shadow-lg"
        >
          <p>{notice.message}</p>
          {notice.action ? (
            <button
              type="button"
              // Inline because meetings.css resets button padding, colour and background.
              style={{
                padding: "6px 12px",
                background: "var(--fb-v2-accent)",
                color: "var(--fb-v2-on-accent)",
              }}
              className="shrink-0 rounded-md font-semibold disabled:opacity-60"
              disabled={notice.action.disabled}
              onClick={notice.action.onClick}
            >
              {notice.action.label}
            </button>
          ) : null}
          {notice.onDismiss ? (
            <button
              type="button"
              className="shrink-0 cursor-pointer text-xs underline"
              onClick={notice.onDismiss}
            >
              Dismiss
            </button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

/** Full-page state while the meeting loads or when it can't be loaded. */
export function MeetingPageMessage({ children }: { children: ReactNode }) {
  return (
    <main className="fb-meeting fb-meeting--waiting">
      <div className="flex h-full min-h-[320px] flex-col items-center justify-center gap-4 p-6 text-center text-sm">
        {children}
      </div>
    </main>
  );
}
