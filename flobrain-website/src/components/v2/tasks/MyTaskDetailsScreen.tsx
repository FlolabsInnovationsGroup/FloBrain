"use client";

import { ArrowUpRight, Check, ChevronLeft } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";

import { formatAssigneeSummary } from "@/lib/taskDisplay";
import type {
  Task,
  TaskReview,
  TaskSubmission,
  TaskSubmissionSnapshot,
  TaskWorkflowStatus,
} from "@/types/task";

import { DesignScrollbar } from "./DesignScrollbar";

import "./MyTaskDetails.css";

type WorkflowTone = "progress" | "review" | "changes" | "approved";

type WorkflowCopy = {
  label: string;
  tone: WorkflowTone;
  bannerTitle: string;
  bannerBody: string;
};

const STEP_LABELS = ["In progress", "In review", "Done"] as const;

const CHECKLIST = [
  "Product structure and navigation documented",
  "Desktop and mobile layouts included",
  "Handoff notes and interaction states included",
] as const;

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
    bannerBody: `Submit your deliverables to the ${reviewerName}. The task stays open until approval.`,
  };
}

function formatMoment(value?: string): string {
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
  return `${datePart} · ${timePart}`;
}

function formatSubmittedAt(value?: string): string {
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

function normalizeUrl(value: string): string {
  return /^https?:\/\//i.test(value) ? value : `https://${value}`;
}

/** Turn "Product structure & web experience · Figma" into a title and source label. */
function parseDeliverable(value: string, fallback?: TaskSubmission) {
  const [rawTitle, ...sourceParts] = value.split("·").map((part) => part.trim());
  const source = sourceParts.join(" · ");
  const title = rawTitle || value.trim() || fallback?.deliverableTitle || "Deliverable";
  const kind = source
    ? source.toLowerCase() === "figma"
      ? "Figma design link"
      : `${source} link`
    : fallback?.deliverableKind;

  return {
    deliverableTitle: title,
    deliverableKind: kind,
    deliverableUrl: /^https?:\/\//i.test(value) ? value : fallback?.deliverableUrl,
  };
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

function DeliverableRow({ title, kind, url }: { title?: string; kind?: string; url?: string }) {
  const meta = [kind, "Version 1"].filter(Boolean).join(" · ");

  const content = (
    <>
      <span className="fb-mytask-deliverable-copy">
        <span className="fb-mytask-deliverable-title">{title || "Deliverable"}</span>
        {meta ? <span className="fb-mytask-deliverable-meta">{meta}</span> : null}
      </span>
      <span className="fb-mytask-deliverable-open">
        Open
        <ArrowUpRight size={14} strokeWidth={2} aria-hidden="true" />
      </span>
    </>
  );

  if (!url) {
    return <div className="fb-mytask-deliverable">{content}</div>;
  }

  return (
    <a className="fb-mytask-deliverable" href={normalizeUrl(url)} target="_blank" rel="noreferrer">
      {content}
    </a>
  );
}

function SubmissionForm({
  formId,
  title,
  link,
  note,
  onLinkChange,
  onNoteChange,
  onSubmit,
}: {
  formId: string;
  title: string;
  link: string;
  note: string;
  onLinkChange: (value: string) => void;
  onNoteChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const linkId = `${formId}-link`;
  const noteId = `${formId}-note`;

  return (
    <Card
      title={title}
      note="* Required fields are complete. Your lead will review these deliverables."
    >
      <form id={formId} className="fb-mytask-form" onSubmit={onSubmit}>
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
              value={link}
              onChange={(event) => onLinkChange(event.target.value)}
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
            value={note}
            onChange={(event) => onNoteChange(event.target.value)}
            required
          />
        </div>

        <div className="fb-mytask-checklist">
          <p className="fb-mytask-checklist-title">Before you submit</p>
          <ul className="fb-mytask-checklist-items">
            {CHECKLIST.map((item) => (
              <li key={item} className="fb-mytask-checklist-item">
                <Check size={16} strokeWidth={3} aria-hidden="true" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      </form>
    </Card>
  );
}

function InReviewCard({ submission, reviewer }: { submission: TaskSubmission; reviewer: string }) {
  return (
    <Card title="Your submission">
      <p className="fb-mytask-meta">
        Version 1 · Submitted {formatSubmittedAt(submission.submittedAt)}
      </p>

      <DeliverableRow
        title={submission.deliverableTitle}
        kind={submission.deliverableKind}
        url={submission.deliverableUrl}
      />

      <p className="fb-mytask-subheading">Submission summary</p>
      <p className="fb-mytask-body-text">{submission.note}</p>

      <p className="fb-mytask-subheading">What happens next</p>
      <div className="fb-mytask-inset fb-mytask-next-box">
        <p className="fb-mytask-inset-title">Waiting for {reviewer}</p>
        <p className="fb-mytask-body-text">
          Your lead can approve the work or request specific changes.
        </p>
        <p className="fb-mytask-body-text">
          Need to correct something? Edit and resubmit before the review.
        </p>
      </div>
    </Card>
  );
}

function FeedbackCard({
  review,
  previous,
}: {
  review: TaskReview;
  previous?: TaskSubmissionSnapshot;
}) {
  return (
    <Card title="Feedback from your lead">
      <p className="fb-mytask-meta">{formatMoment(review.reviewedAt)} · On submission version 1</p>

      <div className="fb-mytask-feedback-box">
        <p className="fb-mytask-feedback-lead">{review.message}</p>
        {review.requestedChanges.length > 0 ? (
          <ol className="fb-mytask-feedback-list">
            {review.requestedChanges.map((item, index) => (
              <li key={item} className="fb-mytask-feedback-item">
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
      <DeliverableRow
        title={previous?.deliverableTitle}
        kind={previous?.deliverableKind}
        url={previous?.deliverableUrl}
      />

      <p className="fb-mytask-subheading">Next step</p>
      <p className="fb-mytask-body-text">
        Update the design, add a short note about what changed, and resubmit. Your previous
        submission and feedback stay in the activity history.
      </p>
    </Card>
  );
}

function ApprovedCard({ submission, review }: { submission: TaskSubmission; review?: TaskReview }) {
  return (
    <Card title="Accepted deliverables">
      <p className="fb-mytask-meta">
        Version 1 · Submitted {formatSubmittedAt(submission.submittedAt)}
      </p>

      <DeliverableRow
        title={submission.deliverableTitle}
        kind={submission.deliverableKind}
        url={submission.deliverableUrl}
      />

      <p className="fb-mytask-subheading">Submission summary</p>
      <p className="fb-mytask-body-text">{submission.note}</p>

      <p className="fb-mytask-subheading">Review outcome</p>
      <div className="fb-mytask-inset fb-mytask-outcome-box">
        <p className="fb-mytask-outcome-title">All acceptance criteria met</p>
        <p className="fb-mytask-outcome-quote">&ldquo;{review?.message}&rdquo;</p>
        <p className="fb-mytask-outcome-note">No further action is needed.</p>
      </div>
    </Card>
  );
}

function TaskSummaryCard({
  task,
  submission,
  copy,
}: {
  task: Task;
  submission: TaskSubmission;
  copy: WorkflowCopy;
}) {
  const rows = [
    { label: "Status", value: copy.label, tone: copy.tone },
    { label: "Assignees", value: formatAssigneeSummary(task.assignedTo) },
    { label: "Team", value: task.team.name },
    { label: "Project", value: task.project.name },
    { label: "Reviewer", value: submission.reviewer.name },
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

function ActivityCard({ task, submission }: { task: Task; submission: TaskSubmission }) {
  let title = "";
  let meta = "";
  let footnote = "";

  if (submission.workflowStatus === "in_progress") {
    title = "You are preparing a submission";
    footnote = "Only submitted work is visible to your lead.";
  } else if (submission.workflowStatus === "in_review") {
    title = `Submitted by ${task.createdBy.name}`;
    meta = formatMoment(submission.submittedAt);
    footnote = "Only submitted work is visible to your lead.";
  } else if (submission.workflowStatus === "changes_requested") {
    title = "Changes requested by your lead";
    meta = formatMoment(submission.review?.reviewedAt);
    footnote = "Submission history is kept when you resubmit.";
  } else {
    title = `Approved by ${submission.review?.reviewer.name ?? submission.reviewer.name}`;
    meta = formatMoment(submission.review?.reviewedAt);
    footnote = "Final submission · Version 1";
  }

  return (
    <section className="fb-mytask-card fb-mytask-side-card" aria-labelledby="fb-mytask-activity">
      <h3 id="fb-mytask-activity" className="fb-mytask-side-title">
        Activity
      </h3>
      <div className="fb-mytask-activity">
        <p className="fb-mytask-activity-title">{title}</p>
        {submission.workflowStatus === "in_progress" ? (
          <p className="fb-mytask-activity-meta">Your work has not been sent yet.</p>
        ) : meta ? (
          <p className="fb-mytask-activity-meta">{meta}</p>
        ) : null}
        <p className="fb-mytask-activity-note">{footnote}</p>
      </div>
    </section>
  );
}

function footerNote(submission: TaskSubmission): string {
  if (submission.workflowStatus === "in_progress") {
    return "Ready to submit · 3 of 3 checks complete";
  }
  if (submission.workflowStatus === "in_review") {
    return "Submitted successfully · Your lead has been notified";
  }
  if (submission.workflowStatus === "changes_requested") {
    return "Task stays open until your lead approves the updated work.";
  }
  return `Completed ${formatMoment(submission.review?.reviewedAt)}`;
}

export function MyTaskDetailsScreen({ task }: { task: Task }) {
  const [submission, setSubmission] = useState<TaskSubmission>(() =>
    task.submission
      ? task.submission
      : {
          workflowStatus: "in_progress",
          reviewer: { id: `${task.team.id}-lead`, name: `${task.team.name} lead` },
          files: [],
        }
  );
  const [link, setLink] = useState(submission.deliverableTitle ?? submission.deliverableUrl ?? "");
  const [note, setNote] = useState(submission.note ?? "");
  const [editing, setEditing] = useState(false);
  const [draftSaved, setDraftSaved] = useState(false);

  const status = submission.workflowStatus;
  const copy = workflowCopy(status, submission.reviewer.name);
  const formId = "fb-mytask-submission-form";

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const deliverable = parseDeliverable(link, submission);
    const previousSnapshot: TaskSubmissionSnapshot | undefined =
      status === "changes_requested"
        ? {
            submittedAt: submission.submittedAt ?? new Date().toISOString(),
            deliverableTitle: submission.deliverableTitle,
            deliverableKind: submission.deliverableKind,
            deliverableUrl: submission.deliverableUrl ?? "",
            note: submission.note ?? "",
            files: submission.files,
          }
        : submission.previous;

    setSubmission((current) => ({
      ...current,
      workflowStatus: "in_review",
      submittedAt: new Date().toISOString(),
      deliverableTitle: deliverable.deliverableTitle,
      deliverableKind: deliverable.deliverableKind,
      deliverableUrl: deliverable.deliverableUrl,
      note: note.trim(),
      review: undefined,
      previous: previousSnapshot,
    }));
    setEditing(false);
    setDraftSaved(false);
  }

  function startEditing() {
    const source = submission.previous ?? submission;
    setLink(source.deliverableTitle ?? source.deliverableUrl ?? "");
    setNote(source.note ?? "");
    setEditing(true);
  }

  function cancelEditing() {
    setEditing(false);
  }

  let mainContent: ReactNode;
  let actions: ReactNode;

  const showForm =
    status === "in_progress" ||
    (editing && (status === "in_review" || status === "changes_requested"));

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
        link={link}
        note={note}
        onLinkChange={setLink}
        onNoteChange={setNote}
        onSubmit={handleSubmit}
      />
    );

    if (status === "in_progress") {
      actions = (
        <>
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            onClick={() => setDraftSaved(true)}
          >
            Save draft
          </button>
          <button type="submit" form={formId} className="fb-mytask-btn fb-mytask-btn-primary">
            Submit for review
          </button>
        </>
      );
    } else if (status === "changes_requested") {
      actions = (
        <>
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            onClick={cancelEditing}
          >
            Cancel
          </button>
          <button type="submit" form={formId} className="fb-mytask-btn fb-mytask-btn-primary">
            Resubmit for review
          </button>
        </>
      );
    } else {
      actions = (
        <>
          <button
            type="button"
            className="fb-mytask-btn fb-mytask-btn-secondary"
            onClick={cancelEditing}
          >
            Cancel
          </button>
          <button type="submit" form={formId} className="fb-mytask-btn fb-mytask-btn-primary">
            Submit for review
          </button>
        </>
      );
    }
  } else if (status === "in_review") {
    mainContent = <InReviewCard submission={submission} reviewer={submission.reviewer.name} />;
    actions = (
      <>
        <button
          type="button"
          className="fb-mytask-btn fb-mytask-btn-secondary"
          onClick={startEditing}
        >
          Edit submission
        </button>
        <Link href="/tasks" className="fb-mytask-btn fb-mytask-btn-primary">
          Back to My Tasks
        </Link>
      </>
    );
  } else if (status === "changes_requested") {
    mainContent = <FeedbackCard review={submission.review!} previous={submission.previous} />;
    actions = (
      <button type="button" className="fb-mytask-btn fb-mytask-btn-primary" onClick={startEditing}>
        Edit &amp; resubmit
      </button>
    );
  } else {
    mainContent = <ApprovedCard submission={submission} review={submission.review} />;
    actions = (
      <Link href="/tasks" className="fb-mytask-btn fb-mytask-btn-primary">
        Back to My Tasks
      </Link>
    );
  }

  const noteText = footerNote(submission);
  const showDraftSaved = draftSaved && status === "in_progress" && !editing;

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

          <div className="fb-mytask-grid">
            <div className="fb-mytask-main">{mainContent}</div>
            <aside className="fb-mytask-side" aria-label="Task details sidebar">
              <TaskSummaryCard task={task} submission={submission} copy={copy} />
              <ActivityCard task={task} submission={submission} />
            </aside>
          </div>

          <footer className="fb-mytask-footer">
            <p className="fb-mytask-footer-note">
              {noteText}
              {showDraftSaved ? " · Draft saved" : ""}
            </p>
            <div className="fb-mytask-footer-actions">{actions}</div>
          </footer>
        </div>
      </DesignScrollbar>
    </div>
  );
}
