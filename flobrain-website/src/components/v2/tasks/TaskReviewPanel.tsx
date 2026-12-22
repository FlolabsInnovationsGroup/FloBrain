"use client";

import { ArrowUpRight, Download } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import {
  TASK_REVIEW_CHANGES_MAX_ITEMS,
  TASK_REVIEW_CHANGE_MAX,
  TASK_REVIEW_MESSAGE_MAX,
  downloadSubmissionFile,
  fetchTaskSubmission,
  reviewTaskSubmission,
  safeHref,
  tasksKeys,
  type SubmissionVersionApi,
} from "@/lib/api/tasks";
import { splitLines } from "@/lib/tasks";
import { formatTaskMoment, useInvalidateTasks } from "./useTaskHelpers";

import "./TaskViews.css";

const WORKFLOW_LABELS = {
  in_progress: "In progress",
  in_review: "Waiting for review",
  changes_requested: "Changes requested",
  approved: "Approved",
} as const;

export function SubmissionVersionView({
  taskId,
  version,
  onDownloadError,
}: {
  taskId: number;
  version: SubmissionVersionApi;
  onDownloadError: (message: string) => void;
}) {
  const href = safeHref(version.deliverable_url);
  return (
    <div className="fb-v2-collab-item">
      <div className="fb-v2-collab-item-head">
        <span className="fb-v2-collab-author">Version {version.version}</span>
        <span className="fb-v2-collab-muted">
          {version.submitted_by.name} · {formatTaskMoment(version.submitted_at)}
        </span>
      </div>
      {href ? (
        <a className="fb-v2-collab-link" href={href} target="_blank" rel="noopener noreferrer">
          {version.deliverable_title || "Open deliverable"}
          <ArrowUpRight size={12} aria-hidden="true" />
        </a>
      ) : null}
      {version.note ? <p className="fb-v2-collab-text">{version.note}</p> : null}
      {version.files.length > 0 ? (
        <ul className="fb-v2-collab-files">
          {version.files.map((file) => (
            <li key={file.id}>
              <button
                type="button"
                className="fb-v2-collab-file"
                onClick={() =>
                  downloadSubmissionFile(taskId, file).catch((err: unknown) =>
                    onDownloadError(apiErrorMessage(err, "The file could not be downloaded."))
                  )
                }
              >
                <Download size={12} aria-hidden="true" />
                {file.name} ({file.size})
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {version.review ? (
        <div className="fb-v2-review-outcome" data-decision={version.review.decision}>
          <p className="fb-v2-collab-muted">
            {version.review.decision === "approved" ? "Approved" : "Changes requested"} by{" "}
            {version.review.reviewer?.name ?? "reviewer"} · {formatTaskMoment(version.review.reviewed_at)}
          </p>
          {version.review.message ? <p className="fb-v2-collab-text">{version.review.message}</p> : null}
          {version.review.requested_changes.length > 0 ? (
            <ol className="fb-v2-review-changes">
              {version.review.requested_changes.map((item, index) => (
                <li key={`${index}-${item}`}>{item}</li>
              ))}
            </ol>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

/**
 * Lead side of the deliverable workflow: shows the current submission and, for a
 * reviewer (can_review), lets them approve or request changes.
 */
export function TaskReviewPanel({ taskId }: { taskId: number }) {
  const queryClient = useQueryClient();
  const invalidateTasks = useInvalidateTasks();
  const [message, setMessage] = useState("");
  const [changes, setChanges] = useState("");
  const [error, setError] = useState("");
  const key = tasksKeys.submission(taskId);
  const submission = useQuery({ queryKey: key, queryFn: () => fetchTaskSubmission(taskId) });

  const review = useMutation({
    mutationFn: (input: Parameters<typeof reviewTaskSubmission>[1]) => reviewTaskSubmission(taskId, input),
    onSuccess: (state) => {
      queryClient.setQueryData(key, state);
      setMessage("");
      setChanges("");
      setError("");
      invalidateTasks();
    },
    onError: (err) => setError(apiErrorMessage(err, "The review could not be saved.")),
  });

  function decide(decision: "approved" | "changes_requested") {
    const text = message.trim();
    const items = splitLines(changes);
    if (text.length > TASK_REVIEW_MESSAGE_MAX) {
      return setError(`The message can be at most ${TASK_REVIEW_MESSAGE_MAX} characters.`);
    }
    if (items.length > TASK_REVIEW_CHANGES_MAX_ITEMS) {
      return setError(`List at most ${TASK_REVIEW_CHANGES_MAX_ITEMS} requested changes.`);
    }
    if (items.some((item) => item.length > TASK_REVIEW_CHANGE_MAX)) {
      return setError(`Each requested change can be at most ${TASK_REVIEW_CHANGE_MAX} characters.`);
    }
    if (decision === "changes_requested" && !text && items.length === 0) {
      return setError("Say what needs to change (a message or at least one requested change).");
    }
    review.mutate({ decision, message: text, requested_changes: decision === "approved" ? [] : items });
  }

  if (submission.isLoading) {
    return (
      <section className="fb-v2-review" aria-label="Deliverable review">
        <p className="fb-v2-collab-muted" role="status">Loading submission…</p>
      </section>
    );
  }
  if (submission.error || !submission.data) {
    return (
      <section className="fb-v2-review" aria-label="Deliverable review">
        <p className="fb-v2-collab-error" role="alert">
          {apiErrorMessage(submission.error, "The submission could not be loaded.")}
        </p>
      </section>
    );
  }

  const state = submission.data;
  return (
    <section className="fb-v2-review" aria-label="Deliverable review">
      <h3 className="fb-v2-review-title">
        Deliverable review
        <span className="fb-v2-collab-tag" data-workflow={state.workflow_status}>
          {WORKFLOW_LABELS[state.workflow_status]}
        </span>
      </h3>
      <p className="fb-v2-collab-muted">Reviewer: {state.reviewer?.name ?? "—"}</p>

      {state.current ? (
        <SubmissionVersionView taskId={taskId} version={state.current} onDownloadError={setError} />
      ) : (
        <p className="fb-v2-collab-muted">Nothing has been submitted yet.</p>
      )}

      {state.can_review ? (
        <form
          className="fb-v2-collab-form"
          noValidate
          onSubmit={(event: FormEvent<HTMLFormElement>) => {
            event.preventDefault();
            decide("approved");
          }}
        >
          <label className="fb-v2-task-detail-panel-field" htmlFor={`review-message-${taskId}`}>
            <span className="fb-v2-task-detail-panel-field-label">Message</span>
            <textarea
              id={`review-message-${taskId}`}
              className="fb-v2-task-input fb-v2-task-textarea"
              rows={3}
              maxLength={TASK_REVIEW_MESSAGE_MAX}
              value={message}
              onChange={(event) => setMessage(event.target.value)}
            />
          </label>
          <label className="fb-v2-task-detail-panel-field" htmlFor={`review-changes-${taskId}`}>
            <span className="fb-v2-task-detail-panel-field-label">Requested changes (one per line)</span>
            <textarea
              id={`review-changes-${taskId}`}
              className="fb-v2-task-input fb-v2-task-textarea"
              rows={3}
              value={changes}
              onChange={(event) => setChanges(event.target.value)}
            />
          </label>
          {error ? <p className="fb-v2-collab-error" role="alert">{error}</p> : null}
          <div className="fb-v2-review-actions">
            <button
              type="button"
              className="fb-v2-board-btn"
              disabled={review.isPending}
              onClick={() => decide("changes_requested")}
            >
              Request changes
            </button>
            <button type="submit" className="fb-v2-board-btn" data-variant="primary" disabled={review.isPending}>
              Approve
            </button>
          </div>
        </form>
      ) : error ? (
        <p className="fb-v2-collab-error" role="alert">{error}</p>
      ) : null}

      {state.previous ? (
        <details className="fb-v2-review-history">
          <summary>Earlier versions ({state.history.length - 1})</summary>
          {state.history.slice(1).map((version) => (
            <SubmissionVersionView key={version.id} taskId={taskId} version={version} onDownloadError={setError} />
          ))}
        </details>
      ) : null}
    </section>
  );
}
