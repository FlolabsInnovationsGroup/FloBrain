import { CircleAlert, ClipboardList } from "lucide-react";

type ActivityLogsEmptyStateProps = {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  /** "error" announces the message and uses the error colour. */
  tone?: "default" | "error";
};

/** V2-styled message for no records, no filter matches, or a failed load. */
export function ActivityLogsEmptyState({
  title,
  description,
  actionLabel,
  onAction,
  tone = "default",
}: ActivityLogsEmptyStateProps) {
  const Icon = tone === "error" ? CircleAlert : ClipboardList;
  return (
    <div
      className="fb-v2-activity-empty"
      data-tone={tone}
      role={tone === "error" ? "alert" : "status"}
    >
      <Icon size={22} className="fb-v2-activity-empty-icon" aria-hidden="true" />
      <p className="fb-v2-activity-empty-title">{title}</p>
      <p className="fb-v2-activity-empty-desc">{description}</p>
      {actionLabel && onAction ? (
        <button type="button" className="fb-v2-btn-ghost" onClick={onAction}>
          {actionLabel}
        </button>
      ) : null}
    </div>
  );
}
