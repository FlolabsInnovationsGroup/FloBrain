"use client";

import { ArrowUpRight, Check, ChevronLeft, Download } from "lucide-react";
import Link from "next/link";
import { useRef, useState, type FormEvent, type ReactNode, type RefObject } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import {
  TASK_FILE_ACCEPT,
  TASK_MAX_FILES,
  TASK_SUBMISSION_NOTE_MAX,
  TASK_SUBMISSION_TITLE_MAX,
  TASK_SUBMISSION_URL_MAX,
  downloadSubmissionFile,
  normalizeDeliverableUrl,
  safeHref,
  saveTaskSubmissionDraft,
  submitTaskSubmission,
  tasksKeys,
  validateTaskFiles,
  type SubmissionInput,
  type SubmissionReviewApi,
  type SubmissionStateApi,
  type SubmissionVersionApi,
} from "@/lib/api/tasks";
import { formatAssigneeSummary } from "@/lib/taskDisplay";
import type { Task, TaskWorkflowStatus } from "@/types/task";

import { DesignScrollbar } from "./DesignScrollbar";
import { TaskCollaborationPanels } from "./TaskCollaborationPanels";
import { formatTaskMoment, useInvalidateTasks } from "./useTaskHelpers";

import "./MyTaskDetails.css";
import "./TaskViews.css";

type WorkflowTone = "progress" | "review" | "changes" | "approved";

type WorkflowCopy = {
  label: string;
  tone: WorkflowTone;
  bannerTitle: string;
  bannerBody: string;
};

const STEP_LABELS = ["In progress", "In review", "Done"] as const;

function workflowCopy(status: TaskWorkflowStatus, reviewerName: string): WorkflowCopy {
  if (status === "in_review") {
    return {
      label: "In review",
      tone: "review",
      bannerTitle: "Your work is ready for review",
      bannerBody: "Your lead has been notified. This task is not marked Done until it is approved.",
    };
  }

  if (status === "changes_requested") {
    return {
      label: "Changes requested",
      tone: "changes",
      bannerTitle: "A few changes are needed",
      bannerBody:
        "Read your lead's feedback, update the deliverables, and submit a new version for review.",
    };
  }

  if (status === "approved") {
    return {
      label: "Done",
      tone: "approved",
      bannerTitle: "Approved — this task is complete",
      bannerBody:
        "Your lead accepted the deliverables. Your task status and dashboard progress now show Done.",
    };
  }

  return {
    label: "In progress",
    tone: "progress",
    bannerTitle: "Ready to share your work?",
    bannerBody: `Submit your deliverables to ${reviewerName}. The task stays open until approval.`,
  };
}

function formatSubmittedAt(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const datePart = date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  const timePart = date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
  return `${datePart} at ${timePart}`;
}

function StepProgress({ status }: { status: TaskWorkflowStatus }) {
  const activeIndex = status === "approved" ? 2 : status === "in_review" ? 1 : 0;

  return (
    <ol className="fb-mytask-steps" aria-label="Task progress">
      {STEP_LABELS.map((label, index) => {
        const active = index === activeIndex;

        return (
          <li
            key={label}
            className="fb-mytask-step"
            data-active={active ? "" : undefined}
            aria-current={active ? "step" : undefined}
          >
            <span className="fb-mytask-step-number">{index + 1}</span>
            <span className="fb-mytask-step-label">{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

function Card({
  title,
  children,
  note,
  className,
}: {
  title: string;
  children: ReactNode;
  note?: string;
  className?: string;
}) {
  return (
    <section className={className ? `fb-mytask-card ${className}` : "fb-mytask-card"}>
      <h3 className="fb-mytask-card-title">{title}</h3>
      {children}
      {note ? <p className="fb-mytask-card-note">{note}</p> : null}
    </section>
  );
}

function DeliverableRow({ version }: { version?: SubmissionVersionApi | null }) {
  const meta = [version?.deliverable_kind, version ? `Version ${version.version}` : ""]
    .filter(Boolean)
    .join(" · ");
  const href = safeHref(version?.deliverable_url);

  const content = (
    <>
      <span className="fb-mytask-deliverable-copy">
        <span className="fb-mytask-deliverable-title">
          {version?.deliverable_title || "Deliverable"}
        </span>
        {meta ? <span className="fb-mytask-deliverable-meta">{meta}</span> : null}
      </span>
      <span className="fb-mytask-deliverable-open">
        Open
        <ArrowUpRight size={14} strokeWidth={2} aria-hidden="true" />
      </span>
    </>
  );

  if (!href) {
    return <div className="fb-mytask-deliverable">{content}</div>;
  }

  return (
    <a className="fb-mytask-deliverable" href={href} target="_blank" rel="noopener noreferrer">
      {content}
    </a>
  );
}

function SubmissionFiles({
  taskId,
  version,
  onError,
}: {
  taskId: number;
  version?: SubmissionVersionApi | null;
  onError: (message: string) => void;
}) {
  if (!version || version.files.length === 0) return null;
  return (
    <ul className="fb-v2-collab-files">
      {version.files.map((file) => (
        <li key={file.id}>
          <button
            type="button"
            className="fb-v2-collab-file"
            onClick={() =>
              downloadSubmissionFile(taskId, file).catch((err: unknown) =>
                onError(apiErrorMessage(err, "The file could not be downloaded."))
              )
            }
          >
            <Download size={12} aria-hidden="true" />
            {file.name} ({file.size})
          </button>
        </li>
      ))}
    </ul>
  );
}

type FormValues = { link: string; title: string; note: string };

function SubmissionForm({
  formId,
  title,
  values,
  checklist,
  error,
  fileInputRef,
  onChange,
  onFilesChange,
  onSubmit,
}: {
  formId: string;
  title: string;
  values: FormValues;
  checklist: readonly string[];
  error: string;
  fileInputRef: RefObject<HTMLInputElement | null>;
  onChange: (values: FormValues) => void;
  onFilesChange: (files: File[]) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const linkId = `${formId}-link`;
  const titleId = `${formId}-title`;
  const noteId = `${formId}-note`;
  const filesId = `${formId}-files`;

  return (
    <Card title={title} note="* Required fields. Your lead will review these deliverables.">
      <form id={formId} className="fb-mytask-form" onSubmit={onSubmit} noValidate>
        <div className="fb-mytask-field">
          <label className="fb-mytask-label" htmlFor={linkId}>
            Deliverable link
            <span className="fb-mytask-required" aria-hidden="true">
              *
            </span>
          </label>
          <div className="fb-mytask-input-shell">
            <input
              id={linkId}
              className="fb-mytask-input"
              type="text"
              inputMode="url"
              placeholder="https://"
              maxLength={TASK_SUBMISSION_URL_MAX}
              value={values.link}
              onChange={(event) => onChange({ ...values, link: event.target.value })}
              required
            />
            <ArrowUpRight
              size={16}
              strokeWidth={2}
              className="fb-mytask-input-icon"
              aria-hidden="true"
            />
          </div>
        </div>

        <div className="fb-mytask-field">
          <label className="fb-mytask-label" htmlFor={titleId}>
            Deliverable name
          </label>
          <input
            id={titleId}
            className="fb-mytask-input"
            type="text"
            maxLength={TASK_SUBMISSION_TITLE_MAX}
            placeholder="e.g. Onboarding flow · Figma"
            value={values.title}
            onChange={(event) => onChange({ ...values, title: event.target.value })}
          />
        </div>

        <div className="fb-mytask-field">
          <label className="fb-mytask-label" htmlFor={noteId}>
            Summary
            <span className="fb-mytask-required" aria-hidden="true">
              *
            </span>
          </label>
          <textarea
            id={noteId}
            className="fb-mytask-textarea"
            rows={3}
            maxLength={TASK_SUBMISSION_NOTE_MAX}
            value={values.note}
            onChange={(event) => onChange({ ...values, note: event.target.value })}
            required
          />
        </div>

        <div className="fb-mytask-field">
          <label className="fb-mytask-label" htmlFor={filesId}>
            Files (optional, up to {TASK_MAX_FILES}, 10 MB each)
          </label>
          <input
            id={filesId}
            ref={fileInputRef}
            className="fb-mytask-input"
            type="file"
            multiple
            accept={TASK_FILE_ACCEPT}
            onChange={(event) => onFilesChange(Array.from(event.target.files ?? []))}
          />
        </div>

        {checklist.length > 0 ? (
          <div className="fb-mytask-checklist">
            <p className="fb-mytask-checklist-title">Before you submit</p>
            <ul className="fb-mytask-checklist-items">
              {checklist.map((item, index) => (
                <li key={`${index}-${item}`} className="fb-mytask-checklist-item">
                  <Check size={16} strokeWidth={3} aria-hidden="true" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {error ? (
          <p className="fb-v2-collab-error" role="alert">
            {error}
          </p>
        ) : null}
      </form>
    </Card>
  );
}

function InReviewCard({
  taskId,
  version,
  reviewer,
  canEdit,
  onError,
}: {
  taskId: number;
  version: SubmissionVersionApi;
  reviewer: string;
  canEdit: boolean;
  onError: (message: string) => void;
}) {
  return (
    <Card title="Your submission">
      <p className="fb-mytask-meta">
        Version {version.version} · Submitted {formatSubmittedAt(version.submitted_at)}
      </p>

      <DeliverableRow version={version} />
      <SubmissionFiles taskId={taskId} version={version} onError={onError} />

      <p className="fb-mytask-subheading">Submission summary</p>
      <p className="fb-mytask-body-text">{version.note}</p>

      <p className="fb-mytask-subheading">What happens next</p>
      <div className="fb-mytask-inset fb-mytask-next-box">
        <p className="fb-mytask-inset-title">Waiting for {reviewer}</p>
        <p className="fb-mytask-body-text">
          Your lead can approve the work or request specific changes.
        </p>
        {canEdit ? (
          <p className="fb-mytask-body-text">
            Need to correct something? Edit and resubmit before the review.
          </p>
        ) : null}
      </div>
    </Card>
  );
}

function FeedbackCard({
  taskId,
  review,
  version,
  onError,
}: {
  taskId: number;
  review: SubmissionReviewApi | null;
  version: SubmissionVersionApi;
  onError: (message: string) => void;
}) {
  return (
    <Card title="Feedback from your lead">
      <p className="fb-mytask-meta">
        {formatTaskMoment(review?.reviewed_at)} · On submission version {version.version}
      </p>

      <div className="fb-mytask-feedback-box">
        {review?.message ? <p className="fb-mytask-feedback-lead">{review.message}</p> : null}
        {review && review.requested_changes.length > 0 ? (
          <ol className="fb-mytask-feedback-list">
            {review.requested_changes.map((item, index) => (
              <li key={`${index}-${item}`} className="fb-mytask-feedback-item">
                <span className="fb-mytask-feedback-number" aria-hidden="true">
                  {index + 1}.
                </span>
                <span>{item}</span>
              </li>
            ))}
          </ol>
        ) : null}
      </div>

      <p className="fb-mytask-subheading">Your previous submission</p>
      <DeliverableRow version={version} />
      <SubmissionFiles taskId={taskId} version={version} onError={onError} />

      <p className="fb-mytask-subheading">Next step</p>
      <p className="fb-mytask-body-text">
        Update your work, add a short note about what changed, and resubmit. Your previous
        submission and feedback stay in the activity history.
      </p>
    </Card>
  );
}

function ApprovedCard({
  taskId,
  version,
  onError,
}: {
  taskId: number;
  version: SubmissionVersionApi;
  onError: (message: string) => void;
}) {
  return (
    <Card title="Accepted deliverables">
      <p className="fb-mytask-meta">
        Version {version.version} · Submitted {formatSubmittedAt(version.submitted_at)}
      </p>

      <DeliverableRow version={version} />
      <SubmissionFiles taskId={taskId} version={version} onError={onError} />

      <p className="fb-mytask-subheading">Submission summary</p>
      <p className="fb-mytask-body-text">{version.note}</p>

      <p className="fb-mytask-subheading">Review outcome</p>
      <div className="fb-mytask-inset fb-mytask-outcome-box">
        <p className="fb-mytask-outcome-title">All acceptance criteria met</p>
        {version.review?.message ? (
          <p className="fb-mytask-outcome-quote">&ldquo;{version.review.message}&rdquo;</p>
        ) : null}
        <p className="fb-mytask-outcome-note">No further action is needed.</p>
      </div>
    </Card>
  );
}

function TaskSummaryCard({
  task,
  reviewer,
  copy,
}: {
  task: Task;
  reviewer: string;
  copy: WorkflowCopy;
}) {
  const rows = [
    { label: "Status", value: copy.label, tone: copy.tone },
    { label: "Assignees", value: formatAssigneeSummary(task.assignedTo) },
    { label: "Team", value: task.team.name },
    { label: "Project", value: task.project.name },
    { label: "Reviewer", value: reviewer },
  ];

  return (
    <section className="fb-mytask-card fb-mytask-side-card" aria-labelledby="fb-mytask-summary">
      <h3 id="fb-mytask-summary" className="fb-mytask-side-title">
        Task summary
      </h3>
      <dl className="fb-mytask-summary-list">
        {rows.map((row) => (
          <div key={row.label} className="fb-mytask-summary-row">
            <dt>{row.label}</dt>
            <dd data-tone={row.tone}>{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

/** Newest first: one entry per submission, plus the review on it. */
function activityEntries(history: readonly SubmissionVersionApi[]) {
  const entries: { key: string; title: string; meta: string }[] = [];
  for (const version of history) {
    if (version.review) {
      entries.push({
        key: `review-${version.id}`,
        title: `${version.review.decision === "approved" ? "Approved" : "Changes requested"} by ${
          version.review.reviewer?.name ?? "reviewer"
        }`,
        meta: formatTaskMoment(version.review.reviewed_at),
      });
    }
    entries.push({
      key: `submit-${version.id}`,
      title: `Version ${version.version} submitted by ${version.submitted_by.name}`,
      meta: formatTaskMoment(version.submitted_at),
    });
  }
  return entries.slice(0, 6);
}

function ActivityCard({ submission }: { submission: SubmissionStateApi }) {
  const entries = activityEntries(submission.history);
  return (
    <section className="fb-mytask-card fb-mytask-side-card" aria-labelledby="fb-mytask-activity">
      <h3 id="fb-mytask-activity" className="fb-mytask-side-title">
        Activity
      </h3>
      {entries.length === 0 ? (
        <div className="fb-mytask-activity">
          <p className="fb-mytask-activity-title">No submissions yet</p>
          <p className="fb-mytask-activity-meta">
            {submission.draft ? "A draft is saved." : "Your work has not been sent yet."}
          </p>
          <p className="fb-mytask-activity-note">Only submitted work is visible to your lead.</p>
        </div>
      ) : (
        entries.map((entry) => (
          <div key={entry.key} className="fb-mytask-activity">
            <p className="fb-mytask-activity-title">{entry.title}</p>
            <p className="fb-mytask-activity-meta">{entry.meta}</p>
          </div>
        ))
      )}
    </section>
  );
}

function footerNote(submission: SubmissionStateApi): string {
  const status = submission.workflow_status;
  if (status === "in_progress") {
    return submission.can_submit ? "Add a link and a summary to submit" : "Waiting for the assignee";
  }
  if (status === "in_review") return "Submitted · Your lead has been notified";
  if (status === "changes_requested") {
    return "Task stays open until your lead approves the updated work.";
  }
  return `Completed ${formatTaskMoment(submission.current?.review?.reviewed_at)}`;
}

function initialValues(submission: SubmissionStateApi): FormValues {
  const source = submission.draft ?? submission.current;
  return {
    link: source?.deliverable_url ?? "",
    title: source?.deliverable_title ?? "",
    note: source?.note ?? "",
  };
}

type MyTaskDetailsScreenProps = {
  task: Task;
  taskId: number;
  submission: SubmissionStateApi;
  currentUserId?: string;
  /** Viewer leads the task's team (may remove others' updates, resources, ideas). */
  isTeamLead?: boolean;
};

export function MyTaskDetailsScreen({
  task,
  taskId,
  submission,
  currentUserId,
  isTeamLead,
}: MyTaskDetailsScreenProps) {
  const queryClient = useQueryClient();
  const invalidateTasks = useInvalidateTasks();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [values, setValues] = useState<FormValues>(() => initialValues(submission));
  const [files, setFiles] = useState<File[]>([]);
  const [editing, setEditing] = useState(false);
  const [draftSaved, setDraftSaved] = useState(false);
  const [error, setError] = useState("");

  const status = submission.workflow_status;
  const reviewerName = submission.reviewer?.name ?? `${task.team.name} lead`;
  const copy = workflowCopy(status, reviewerName);
  const formId = "fb-mytask-submission-form";
  const current = submission.current;
  const canEditPending =
    submission.can_submit && Boolean(current) && current?.submitted_by.id === currentUserId;

  function resetFiles() {
    setFiles([]);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  const submit = useMutation({
    mutationFn: (input: SubmissionInput) => submitTaskSubmission(taskId, input),
    onSuccess: (state) => {
      queryClient.setQueryData(tasksKeys.submission(taskId), state);
      setEditing(false);
      setDraftSaved(false);
      setError("");
      resetFiles();
      invalidateTasks();
    },
    onError: (err) => setError(apiErrorMessage(err, "Your work could not be submitted.")),
  });

  const saveDraft = useMutation({
    mutationFn: (input: Partial<SubmissionInput>) => saveTaskSubmissionDraft(taskId, input),
    onSuccess: () => {
      setDraftSaved(true);
      setError("");
      resetFiles();
      void queryClient.invalidateQueries({ queryKey: tasksKeys.submission(taskId) });
    },
    onError: (err) => setError(apiErrorMessage(err, "The draft could not be saved.")),
  });

  /** Validates the form; returns the payload or null after showing an error. */
  function collect(requireAll: boolean): SubmissionInput | null {
    const link = values.link.trim();
    const url = normalizeDeliverableUrl(link);
    const note = values.note.trim();
    const title = values.title.trim();
    if ((requireAll || link) && !url) {
      setError("Enter a valid http(s) link to your deliverable.");
      return null;
    }
    if (url.length > TASK_SUBMISSION_URL_MAX) {
      setError(`The link can be at most ${TASK_SUBMISSION_URL_MAX} characters.`);
      return null;
    }
    if (requireAll && !note) {
      setError("Add a short summary of your work.");
      return null;
    }
    if (note.length > TASK_SUBMISSION_NOTE_MAX) {
      setError(`The summary can be at most ${TASK_SUBMISSION_NOTE_MAX} characters.`);
      return null;
    }
    if (title.length > TASK_SUBMISSION_TITLE_MAX) {
      setError(`The deliverable name can be at most ${TASK_SUBMISSION_TITLE_MAX} characters.`);
      return null;
    }
    const fileError = validateTaskFiles(files);
    if (fileError) {
      setError(fileError);
      return null;
    }
    setError("");
    return { deliverable_url: url, note, deliverable_title: title, files };
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const input = collect(true);
    if (input) submit.mutate(input);
  }

  function handleSaveDraft() {
    const input = collect(false);
    if (input) saveDraft.mutate(input);
  }

  function startEditing() {
    setValues(initialValues(submission));
    resetFiles();
    setError("");
    setEditing(true);
  }

  const busy = submit.isPending || saveDraft.isPending;
  let mainContent: ReactNode;
  let actions: ReactNode;

  const showForm =
    submission.can_submit &&
    (status === "in_progress" ||
      (editing && (status === "in_review" || status === "changes_requested")));

  if (showForm) {
    const formTitle =
      status === "in_review"
        ? "Edit your submission"
        : status === "changes_requested"
          ? "Update your submission"
          : "Submit your work";

    mainContent = (
      <SubmissionForm
        formId={formId}
        title={formTitle}
        values={values}
        checklist={task.sections.acceptanceCriteria}
        error={error}
        fileInputRef={fileInputRef}
        onChange={setValues}
        onFilesChange={setFiles}
        onSubmit={handleSubmit}
      />
    );

    actions = (
      <>
        {status === "in_progress" ? (
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            disabled={busy}
            onClick={handleSaveDraft}
          >
            {saveDraft.isPending ? "Saving…" : "Save draft"}
          </button>
        ) : (
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            onClick={() => setEditing(false)}
          >
            Cancel
          </button>
        )}
        <button
          type="submit"
          form={formId}
          className="fb-mytask-btn fb-mytask-btn-primary"
          disabled={busy}
        >
          {submit.isPending
            ? "Submitting…"
            : status === "changes_requested"
              ? "Resubmit for review"
              : "Submit for review"}
        </button>
      </>
    );
  } else if (status === "in_review" && current) {
    mainContent = (
      <InReviewCard
        taskId={taskId}
        version={current}
        reviewer={reviewerName}
        canEdit={canEditPending}
        onError={setError}
      />
    );
    actions = (
      <>
        {canEditPending ? (
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            onClick={startEditing}
          >
            Edit submission
          </button>
        ) : null}
        <Link href="/tasks" className="fb-mytask-btn fb-mytask-btn-primary">
          Back to My Tasks
        </Link>
      </>
    );
  } else if (status === "changes_requested" && current) {
    mainContent = (
      <FeedbackCard taskId={taskId} review={current.review} version={current} onError={setError} />
    );
    actions = submission.can_submit ? (
      <button type="button" className="fb-mytask-btn fb-mytask-btn-primary" onClick={startEditing}>
        Edit &amp; resubmit
      </button>
    ) : null;
  } else if (status === "approved" && current) {
    mainContent = <ApprovedCard taskId={taskId} version={current} onError={setError} />;
    actions = (
      <Link href="/tasks" className="fb-mytask-btn fb-mytask-btn-primary">
        Back to My Tasks
      </Link>
    );
  } else {
    mainContent = (
      <Card title="No submission yet">
        <p className="fb-mytask-body-text">
          Only people assigned to this task can submit work for review.
        </p>
      </Card>
    );
    actions = (
      <Link href="/tasks" className="fb-mytask-btn fb-mytask-btn-primary">
        Back to My Tasks
      </Link>
    );
  }

  const showDraftSaved = draftSaved && status === "in_progress";
  const isTaskCreator = Boolean(currentUserId) && task.createdBy.id === currentUserId;

  return (
    <div className="fb-mytask-detail">
      <DesignScrollbar
        className="fb-mytask-detail-row"
        viewportClassName="fb-mytask-detail-viewport"
      >
        <div className="fb-mytask-body">
          <header className="fb-mytask-header">
            <div className="fb-mytask-topline">
              <Link href="/tasks" className="fb-mytask-back">
                <ChevronLeft size={14} strokeWidth={2} aria-hidden="true" />
                Back to Tasks
              </Link>
              <span className="fb-mytask-view-pill">INTERN VIEW</span>
            </div>

            <h2 className="fb-mytask-title">{task.title}</h2>

            <p className="fb-mytask-breadcrumb">
              <span>{task.project.name}</span>
              <span className="fb-mytask-breadcrumb-sep" aria-hidden="true">
                /
              </span>
              <span>{task.team.name}</span>
              <span className="fb-mytask-breadcrumb-dot" aria-hidden="true">
                ·
              </span>
              <span>Task details</span>
            </p>
          </header>

          <StepProgress status={status} />

          <section className="fb-mytask-banner" data-tone={copy.tone} role="status">
            <p className="fb-mytask-banner-title">{copy.bannerTitle}</p>
            <p className="fb-mytask-banner-body">{copy.bannerBody}</p>
          </section>

          {!showForm && error ? (
            <p className="fb-v2-collab-error" role="alert">
              {error}
            </p>
          ) : null}

          <div className="fb-mytask-grid">
            <div className="fb-mytask-main">{mainContent}</div>
            <aside className="fb-mytask-side" aria-label="Task details sidebar">
              <TaskSummaryCard task={task} reviewer={reviewerName} copy={copy} />
              <ActivityCard submission={submission} />
            </aside>
          </div>

          <footer className="fb-mytask-footer">
            <p className="fb-mytask-footer-note">
              {footerNote(submission)}
              {showDraftSaved ? " · Draft saved" : ""}
            </p>
            <div className="fb-mytask-footer-actions">{actions}</div>
          </footer>

          <div className="fb-mytask-collab">
            <TaskCollaborationPanels
              taskId={taskId}
              currentUserId={currentUserId}
              isTaskCreator={isTaskCreator}
              isTeamLead={isTeamLead}
            />
          </div>
        </div>
      </DesignScrollbar>
    </div>
  );
}
