"use client";

import Link from "next/link";
import { ArrowLeft, Check, Plus } from "lucide-react";
import { useState, type CSSProperties } from "react";

import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";

import type {
  ProjectDetail,
  ProjectGoal,
  ProjectStatus,
  ProjectTimelineState,
} from "../../../components/types";

import "./ProjectDetails.css";

type ProjectDetailsScreenProps = {
  project: ProjectDetail;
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

function GoalList({ goals }: { goals: ProjectGoal[] }) {
  const [items, setItems] = useState(goals);

  return (
    <ul className="fb-project-goals">
      {items.map((goal) => (
        <li key={goal.id}>
          <label className="fb-project-goal">
            <input
              type="checkbox"
              className="sr-only"
              checked={goal.done}
              onChange={() =>
                setItems((current) =>
                  current.map((item) =>
                    item.id === goal.id ? { ...item, done: !item.done } : item
                  )
                )
              }
            />
            <span className="fb-project-goal-box" aria-hidden="true">
              {goal.done ? <Check size={12} strokeWidth={3} /> : null}
            </span>
            <span>{goal.label}</span>
          </label>
        </li>
      ))}
    </ul>
  );
}

function TimelineMarker({ state }: { state: ProjectTimelineState }) {
  return (
    <span className="fb-project-timeline-marker" data-state={state} aria-hidden="true">
      {state === "done" ? <Check size={18} strokeWidth={3} /> : null}
    </span>
  );
}

export function ProjectDetailsScreen({ project }: ProjectDetailsScreenProps) {
  const progress = clampProgress(project.progress);
  const tone = statusTone(project.status);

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
              <Link href="/leadership/projects/new" className="fb-project-btn">
                Edit Project
              </Link>
              <Link href="/leadership/tasks/new" className="fb-project-btn">
                <Plus size={16} strokeWidth={2.5} aria-hidden="true" />
                Add Task
              </Link>
            </div>
          </header>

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
                  <p className="fb-project-description">{project.description}</p>

                  <h4 className="fb-project-subtitle">Project Goals</h4>
                  <GoalList goals={project.goals} />
                </section>

                <section className="fb-project-card" aria-labelledby="project-timeline-heading">
                  <div className="fb-project-card-header">
                    <h3 id="project-timeline-heading" className="fb-project-card-title">
                      Project Timeline
                    </h3>
                    <button
                      type="button"
                      className="fb-project-icon-button"
                      aria-label="Add milestone"
                    >
                      <Plus size={16} strokeWidth={2.5} aria-hidden="true" />
                    </button>
                  </div>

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

                  <ul className="fb-project-milestones">
                    {project.milestones.map((milestone) => {
                      const milestoneProgress = clampProgress(milestone.progress);
                      const complete = milestoneProgress >= 100;

                      return (
                        <li key={milestone.id} className="fb-project-milestone">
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
                          <span className="fb-project-milestone-percent">{milestoneProgress}%</span>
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
