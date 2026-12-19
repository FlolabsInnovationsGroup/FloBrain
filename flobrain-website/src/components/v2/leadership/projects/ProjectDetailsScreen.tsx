"use client";

import Link from "next/link";
import { ArrowLeft, Check, Plus } from "lucide-react";
import { useState, type CSSProperties, type FormEvent, type ReactNode } from "react";

import { ConfirmButton } from "@/components/v2/form/ConfirmButton";
import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";
import { PROJECT_ITEM_LABEL_MAX_LENGTH, parseProgress, validateItemLabel } from "@/lib/projects";

import type {
  ProjectDetail,
  ProjectGoal,
  ProjectMilestone,
  ProjectStatus,
  ProjectTimelineState,
} from "./types";

import "./ProjectDetails.css";

/** Goal and milestone changes; ids are the API's numeric ids as strings. */
export type ProjectDetailActions = {
  toggleGoal: (goalId: string, done: boolean) => void;
  addGoal: (label: string) => void;
  deleteGoal: (goalId: string) => void;
  addMilestone: (input: { label: string; progress: number; targetDate: string }) => void;
  updateMilestoneProgress: (milestoneId: string, progress: number) => void;
  deleteMilestone: (milestoneId: string) => void;
};

type ProjectDetailsScreenProps = {
  project: ProjectDetail;
  /** Given only when the caller may edit; without it the screen is read-only. */
  actions?: ProjectDetailActions;
  /** Opens the edit form; when absent "Edit Project" is hidden. */
  onEdit?: () => void;
  onDelete?: () => void;
  deleting?: boolean;
  /** Edit form, shown under the header. */
  editor?: ReactNode;
  /** Error from the last change, shown under the header. */
  feedback?: string;
};

function clampProgress(value: number): number {
  return Math.min(100, Math.max(0, Math.round(value)));
}

function statusTone(status: ProjectStatus): "on-track" | "at-risk" | "completed" {
  if (status === "At Risk") return "at-risk";
  if (status === "Completed") return "completed";
  return "on-track";
}

function ProgressDonut({ value }: { value: number }) {
  const progress = clampProgress(value);
  const style = { "--fb-project-progress": `${progress}%` } as CSSProperties;

  return (
    <span
      className="fb-project-donut"
      style={style}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={progress}
      aria-label="Project progress"
    />
  );
}

function ProjectStat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="fb-project-stat">
      <span className="fb-project-stat-label">{label}</span>
      <strong className="fb-project-stat-value">{value}</strong>
    </div>
  );
}

function LabelForm({
  label,
  placeholder,
  onAdd,
}: {
  label: string;
  placeholder: string;
  onAdd: (value: string) => void;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = validateItemLabel(value);
    if (problem) {
      setError(problem);
      return;
    }
    onAdd(value.trim());
    setValue("");
    setError("");
  }

  return (
    <form className="fb-project-inline-form" onSubmit={handleSubmit} aria-label={label}>
      <input
        className="fb-project-input"
        aria-label={label}
        placeholder={placeholder}
        maxLength={PROJECT_ITEM_LABEL_MAX_LENGTH}
        value={value}
        onChange={(event) => {
          setValue(event.target.value);
          setError("");
        }}
      />
      <button type="submit" className="fb-project-text-btn">
        Add
      </button>
      {error ? (
        <span className="fb-project-edit-error" role="alert">
          {error}
        </span>
      ) : null}
    </form>
  );
}

function GoalList({ goals, actions }: { goals: ProjectGoal[]; actions?: ProjectDetailActions }) {
  return (
    <>
      {goals.length === 0 ? <p className="fb-project-status-line">No goals yet.</p> : null}
      <ul className="fb-project-goals">
        {goals.map((goal) => (
          <li key={goal.id} className="fb-project-goal-row">
            <label className="fb-project-goal">
              <input
                type="checkbox"
                className="sr-only"
                checked={goal.done}
                disabled={!actions}
                onChange={() => actions?.toggleGoal(goal.id, !goal.done)}
              />
              <span className="fb-project-goal-box" aria-hidden="true">
                {goal.done ? <Check size={12} strokeWidth={3} /> : null}
              </span>
              <span>{goal.label}</span>
            </label>
            {actions ? (
              <span className="fb-project-row-actions">
                <ConfirmButton
                  label={`Delete goal ${goal.label}`}
                  question="Delete this goal?"
                  onConfirm={() => actions.deleteGoal(goal.id)}
                >
                  Delete
                </ConfirmButton>
              </span>
            ) : null}
          </li>
        ))}
      </ul>
      {actions ? <LabelForm label="New goal" placeholder="Add a goal" onAdd={actions.addGoal} /> : null}
    </>
  );
}

function MilestoneProgressInput({
  milestone,
  onCommit,
}: {
  milestone: ProjectMilestone;
  onCommit: (progress: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const value = draft ?? String(clampProgress(milestone.progress));
  const invalid = draft !== null && parseProgress(draft) === null;

  function commit() {
    if (draft === null) return;
    const parsed = parseProgress(draft);
    setDraft(null);
    if (parsed !== null && parsed !== milestone.progress) onCommit(parsed);
  }

  return (
    <input
      className="fb-project-input fb-project-input--narrow"
      type="number"
      min={0}
      max={100}
      step={1}
      inputMode="numeric"
      aria-label={`${milestone.label} progress percent`}
      aria-invalid={invalid || undefined}
      value={value}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          commit();
        }
      }}
    />
  );
}

function MilestoneForm({ onAdd }: { onAdd: ProjectDetailActions["addMilestone"] }) {
  const [label, setLabel] = useState("");
  const [progress, setProgress] = useState("0");
  const [targetDate, setTargetDate] = useState("");
  const [error, setError] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const problem = validateItemLabel(label);
    const parsed = parseProgress(progress);
    if (problem) return setError(problem);
    if (parsed === null) return setError("Progress must be a whole number from 0 to 100.");
    onAdd({ label: label.trim(), progress: parsed, targetDate });
    setLabel("");
    setProgress("0");
    setTargetDate("");
    setError("");
  }

  return (
    <form className="fb-project-inline-form" onSubmit={handleSubmit} aria-label="New milestone">
      <label>
        Milestone
        <input
          className="fb-project-input"
          maxLength={PROJECT_ITEM_LABEL_MAX_LENGTH}
          value={label}
          onChange={(event) => setLabel(event.target.value)}
        />
      </label>
      <label>
        Progress %
        <input
          className="fb-project-input fb-project-input--narrow"
          type="number"
          min={0}
          max={100}
          value={progress}
          onChange={(event) => setProgress(event.target.value)}
        />
      </label>
      <label>
        Target date
        <input
          className="fb-project-input"
          type="date"
          value={targetDate}
          onChange={(event) => setTargetDate(event.target.value)}
        />
      </label>
      <button type="submit" className="fb-project-text-btn">
        Add milestone
      </button>
      {error ? (
        <span className="fb-project-edit-error" role="alert">
          {error}
        </span>
      ) : null}
    </form>
  );
}

function TimelineMarker({ state }: { state: ProjectTimelineState }) {
  return (
    <span className="fb-project-timeline-marker" data-state={state} aria-hidden="true">
      {state === "done" ? <Check size={18} strokeWidth={3} /> : null}
    </span>
  );
}

export function ProjectDetailsScreen({
  project,
  actions,
  onEdit,
  onDelete,
  deleting = false,
  editor,
  feedback,
}: ProjectDetailsScreenProps) {
  const progress = clampProgress(project.progress);
  const tone = statusTone(project.status);
  const [addingMilestone, setAddingMilestone] = useState(false);

  return (
    <div className="fb-project-detail">
      <Link href="/leadership/projects" className="fb-project-back">
        <ArrowLeft size={14} strokeWidth={2} aria-hidden="true" />
        Back to Projects
      </Link>

      <DesignScrollbar
        className="fb-project-detail-row"
        viewportClassName="fb-project-detail-viewport"
      >
        <div className="fb-project-detail-body">
          <header className="fb-project-detail-header">
            <div className="fb-project-detail-heading">
              <div className="fb-project-detail-title-row">
                <h2 className="fb-project-detail-title">{project.name}</h2>
                <span className="fb-project-status" data-tone={tone}>
                  {project.status.toUpperCase()}
                </span>
              </div>

              <p className="fb-project-detail-meta">
                <span>Team: {project.team}</span>
                <span className="fb-project-detail-divider" aria-hidden="true">
                  |
                </span>
                <span>Project Lead: {project.teamLead}</span>
                <span className="fb-project-detail-divider" aria-hidden="true">
                  |
                </span>
                <span>Target Date: {project.targetDate}</span>
              </p>
            </div>

            <div className="fb-project-actions">
              <Link href="/docs" className="fb-project-btn">
                Files
              </Link>
              {onEdit ? (
                <button type="button" className="fb-project-btn" onClick={onEdit}>
                  Edit Project
                </button>
              ) : null}
              <Link href="/leadership/tasks/new" className="fb-project-btn">
                <Plus size={16} strokeWidth={2.5} aria-hidden="true" />
                Add Task
              </Link>
              {onDelete ? (
                <ConfirmButton
                  className="fb-project-btn"
                  label="Delete Project"
                  question={`Delete ${project.name} and all its goals and milestones?`}
                  confirmLabel="Yes, delete project"
                  disabled={deleting}
                  onConfirm={onDelete}
                >
                  {deleting ? "Deleting…" : "Delete Project"}
                </ConfirmButton>
              ) : null}
            </div>
          </header>

          {feedback ? (
            <p className="fb-project-alert" role="alert">
              {feedback}
            </p>
          ) : null}
          {editor}

          <section className="fb-project-stats" aria-label="Project summary">
            <ProjectStat label="Tasks" value={project.tasks} />
            <ProjectStat label="Interns" value={project.interns} />
            <ProjectStat label="Milestones" value={project.milestones.length} />
            <div className="fb-project-stat fb-project-stat-progress">
              <ProgressDonut value={progress} />
              <div className="fb-project-stat-progress-copy">
                <span className="fb-project-stat-label">Project Progress</span>
                <strong className="fb-project-stat-value">{progress}%</strong>
              </div>
            </div>
          </section>

          <div className="fb-project-tab-row">
            <button type="button" className="fb-project-tab" aria-current="page">
              Overview
            </button>
          </div>

          <div className="fb-project-content">
            <Link href="/leadership/projects" className="fb-project-back-subtle">
              <ArrowLeft size={13} strokeWidth={2} aria-hidden="true" />
              Back to projects
            </Link>

            <div className="fb-project-grid">
              <div className="fb-project-column">
                <section className="fb-project-card" aria-labelledby="project-overview-heading">
                  <h3 id="project-overview-heading" className="fb-project-card-title">
                    Project Overview
                  </h3>
                  <p className="fb-project-description">
                    {project.description || "No description yet."}
                  </p>

                  <h4 className="fb-project-subtitle">Project Goals</h4>
                  <GoalList goals={project.goals} actions={actions} />
                </section>

                <section className="fb-project-card" aria-labelledby="project-timeline-heading">
                  <div className="fb-project-card-header">
                    <h3 id="project-timeline-heading" className="fb-project-card-title">
                      Project Timeline
                    </h3>
                    {actions ? (
                      <button
                        type="button"
                        className="fb-project-icon-button"
                        aria-label="Add milestone"
                        aria-expanded={addingMilestone}
                        onClick={() => setAddingMilestone((open) => !open)}
                      >
                        <Plus size={16} strokeWidth={2.5} aria-hidden="true" />
                      </button>
                    ) : null}
                  </div>

                  {actions && addingMilestone ? <MilestoneForm onAdd={actions.addMilestone} /> : null}
                  {project.timeline.length === 0 ? (
                    <p className="fb-project-status-line">
                      Milestones with a target date appear here.
                    </p>
                  ) : null}

                  <ol className="fb-project-timeline">
                    {project.timeline.map((stage) => (
                      <li
                        key={stage.id}
                        className="fb-project-timeline-stage"
                        data-line={stage.state === "done" ? "done" : "pending"}
                      >
                        <TimelineMarker state={stage.state} />
                        <span className="fb-project-timeline-label">{stage.label}</span>
                        <span className="fb-project-timeline-date">{stage.date}</span>
                      </li>
                    ))}
                  </ol>
                </section>
              </div>

              <div className="fb-project-column">
                <section className="fb-project-card" aria-labelledby="project-milestones-heading">
                  <h3 id="project-milestones-heading" className="fb-project-card-title">
                    Milestone Progress
                  </h3>

                  {project.milestones.length === 0 ? (
                    <p className="fb-project-status-line">No milestones yet.</p>
                  ) : null}
                  <ul className="fb-project-milestones">
                    {project.milestones.map((milestone) => {
                      const milestoneProgress = clampProgress(milestone.progress);
                      const complete = milestoneProgress >= 100;

                      return (
                        <li
                          key={milestone.id}
                          className="fb-project-milestone"
                          data-editable={actions ? "true" : undefined}
                        >
                          <span
                            className="fb-project-milestone-mark"
                            data-complete={complete ? "true" : undefined}
                            aria-hidden="true"
                          >
                            {complete ? <Check size={15} strokeWidth={3} /> : null}
                          </span>
                          <span className="fb-project-milestone-label">{milestone.label}</span>
                          <span
                            className="fb-project-milestone-track"
                            role="progressbar"
                            aria-valuemin={0}
                            aria-valuemax={100}
                            aria-valuenow={milestoneProgress}
                            aria-label={`${milestone.label} progress`}
                          >
                            <span
                              className="fb-project-milestone-fill"
                              style={{ width: `${milestoneProgress}%` }}
                            />
                          </span>
                          {actions ? (
                            <span className="fb-project-row-actions">
                              <MilestoneProgressInput
                                milestone={milestone}
                                onCommit={(value) => actions.updateMilestoneProgress(milestone.id, value)}
                              />
                              <ConfirmButton
                                label={`Delete milestone ${milestone.label}`}
                                question="Delete this milestone?"
                                onConfirm={() => actions.deleteMilestone(milestone.id)}
                              >
                                Delete
                              </ConfirmButton>
                            </span>
                          ) : (
                            <span className="fb-project-milestone-percent">{milestoneProgress}%</span>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                </section>

                <section className="fb-project-card" aria-labelledby="project-details-heading">
                  <h3 id="project-details-heading" className="fb-project-card-title">
                    Key Details
                  </h3>

                  <dl className="fb-project-key-details">
                    <div>
                      <dt>Project Type</dt>
                      <dd>{project.projectType}</dd>
                    </div>
                    <div>
                      <dt>Team</dt>
                      <dd>{project.team}</dd>
                    </div>
                    <div>
                      <dt>Project Lead</dt>
                      <dd>{project.teamLead}</dd>
                    </div>
                    <div>
                      <dt>Target Date</dt>
                      <dd>{project.targetDate}</dd>
                    </div>
                    <div>
                      <dt>Status</dt>
                      <dd className="fb-project-key-status" data-tone={tone}>
                        {project.status}
                      </dd>
                    </div>
                  </dl>
                </section>
              </div>
            </div>
          </div>
        </div>
      </DesignScrollbar>
    </div>
  );
}
