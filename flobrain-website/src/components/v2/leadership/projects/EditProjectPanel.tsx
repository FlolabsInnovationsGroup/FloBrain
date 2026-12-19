"use client";

import { useState, type FormEvent } from "react";

import { useDirectorySearch } from "@/components/v2/form/useDirectorySearch";
import {
  PROJECT_DESCRIPTION_MAX_LENGTH,
  PROJECT_NAME_MAX_LENGTH,
  PROJECT_STATUS_OPTIONS,
  PROJECT_TYPE_MAX_LENGTH,
  editFormFromProject,
  toUpdateProjectPayload,
  validateEditProject,
  type EditProjectErrors,
  type EditProjectFormState,
} from "@/lib/projects";
import { PROJECT_PRIORITY_OPTIONS } from "@/lib/tasks";
import type { ProjectDetailApi, ProjectStatusApi, UpdateProjectPayload } from "@/lib/api/projects";
import type { ProjectPriority } from "@/types/task";

type EditProjectPanelProps = {
  project: ProjectDetailApi;
  saving: boolean;
  onSave: (payload: UpdateProjectPayload) => void;
  onCancel: () => void;
};

/** Edits the project's own fields (PATCH /api/projects/{id}/). The team can't change. */
export function EditProjectPanel({ project, saving, onSave, onCancel }: EditProjectPanelProps) {
  const [form, setForm] = useState<EditProjectFormState>(() => editFormFromProject(project));
  const [errors, setErrors] = useState<EditProjectErrors>({});
  // The project lead must be on the project's team.
  const teamPeople = useDirectorySearch("", { teamId: project.team_id });
  const people = teamPeople.users;
  const leadMissing = Boolean(form.projectManagerId) && !people.some((p) => p.id === form.projectManagerId);

  function update<K extends keyof EditProjectFormState>(field: K, value: EditProjectFormState[K]) {
    setForm((previous) => ({ ...previous, [field]: value }));
    setErrors((previous) => ({ ...previous, [field]: undefined }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next = validateEditProject(form);
    setErrors(next);
    if (Object.values(next).some(Boolean)) return;
    onSave(toUpdateProjectPayload(form));
  }

  return (
    <form className="fb-project-edit" onSubmit={handleSubmit} aria-label="Edit project" noValidate>
      <label>
        Project name
        <input
          className="fb-project-input"
          maxLength={PROJECT_NAME_MAX_LENGTH}
          value={form.name}
          aria-invalid={errors.name ? true : undefined}
          onChange={(event) => update("name", event.target.value)}
        />
        {errors.name ? <span className="fb-project-edit-error">{errors.name}</span> : null}
      </label>
      <label>
        Project type
        <input
          className="fb-project-input"
          maxLength={PROJECT_TYPE_MAX_LENGTH}
          value={form.projectType}
          placeholder="e.g. Product (MVP)"
          onChange={(event) => update("projectType", event.target.value)}
        />
        {errors.projectType ? <span className="fb-project-edit-error">{errors.projectType}</span> : null}
      </label>
      <label className="fb-project-edit-wide">
        Description
        <textarea
          className="fb-project-input"
          rows={3}
          maxLength={PROJECT_DESCRIPTION_MAX_LENGTH}
          value={form.description}
          onChange={(event) => update("description", event.target.value)}
        />
        {errors.description ? <span className="fb-project-edit-error">{errors.description}</span> : null}
      </label>
      <label>
        Project lead
        <select
          className="fb-project-input"
          value={form.projectManagerId}
          onChange={(event) => update("projectManagerId", event.target.value)}
        >
          <option value="">{teamPeople.isLoading && people.length === 0 ? "Loading…" : "No lead"}</option>
          {leadMissing ? <option value={form.projectManagerId}>{project.team_lead}</option> : null}
          {people.map((person) => (
            <option key={person.id} value={person.id}>
              {person.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Target date
        <input
          className="fb-project-input"
          type="date"
          value={form.targetDate}
          onChange={(event) => update("targetDate", event.target.value)}
        />
        {errors.targetDate ? <span className="fb-project-edit-error">{errors.targetDate}</span> : null}
      </label>
      <label>
        Priority
        <select
          className="fb-project-input"
          value={form.priority}
          onChange={(event) => update("priority", event.target.value as ProjectPriority)}
        >
          {PROJECT_PRIORITY_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Status
        <select
          className="fb-project-input"
          value={form.status}
          onChange={(event) => update("status", event.target.value as ProjectStatusApi)}
        >
          {PROJECT_STATUS_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <div className="fb-project-edit-actions">
        <button type="button" className="fb-project-text-btn" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" className="fb-project-btn" disabled={saving}>
          {saving ? "Saving…" : "Save changes"}
        </button>
      </div>
    </form>
  );
}
