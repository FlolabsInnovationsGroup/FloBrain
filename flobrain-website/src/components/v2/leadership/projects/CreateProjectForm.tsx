"use client";

import { useState, type FormEvent } from "react";
import { ChevronDown } from "lucide-react";

import { ChoiceGroup } from "@/components/v2/form/ChoiceGroup";
import { FormField, fieldControlProps } from "@/components/v2/form/FormField";
import { MemberPicker } from "@/components/v2/form/MemberPicker";
import {
  CREATE_PROJECT_FIELD_ORDER,
  PROJECT_DESCRIPTION_MAX_LENGTH,
  PROJECT_NAME_MAX_LENGTH,
  PROJECT_STATUS_OPTIONS,
  emptyCreateProjectForm,
  validateCreateProject,
  type CreateProjectErrors,
  type CreateProjectField,
  type CreateProjectFormState,
} from "@/lib/projects";
import { PROJECT_PRIORITY_OPTIONS, todayISO } from "@/lib/tasks";
import type { ProjectStatusApi } from "@/lib/api/projects";
import type { TaskOption } from "@/types/task";

// Shared form styles (.fb-v2-task-*). Create Project's own styles are in globals.css.
import "@/components/v2/tasks/CreateTaskForm.css";

export type CreateProjectOptions = {
  teams: readonly TaskOption[];
  people: readonly TaskOption[];
};

type CreateProjectFormProps = {
  options: CreateProjectOptions;
  /** True while teams and people are still loading. */
  optionsLoading?: boolean;
  submitting?: boolean;
  /**
   * Called when the team changes. People must belong to the project's team,
   * so the manager and members are cleared and the parent reloads `people`.
   */
  onTeamChange?: (teamId: string) => void;
  /** Member picker options when they differ from `options.people` (server search). */
  memberOptions?: readonly TaskOption[];
  /** Server-side member search (see MemberPicker). */
  onPeopleSearch?: (query: string) => void;
  peopleLoading?: boolean;
  /** Message in the member list, e.g. "Choose a team first". */
  peopleMessage?: string;
  /** Called with valid form values. The form itself never saves anything. */
  onSubmit: (form: CreateProjectFormState) => void;
  onCancel: () => void;
};

export function CreateProjectForm({
  options,
  optionsLoading = false,
  submitting = false,
  onTeamChange,
  memberOptions,
  onPeopleSearch,
  peopleLoading = false,
  peopleMessage,
  onSubmit,
  onCancel,
}: CreateProjectFormProps) {
  const [form, setForm] = useState<CreateProjectFormState>(emptyCreateProjectForm);
  const [errors, setErrors] = useState<CreateProjectErrors>({});
  // Labels of chosen members, kept when a new search replaces `options.people`.
  const [chosenPeople, setChosenPeople] = useState<TaskOption[]>([]);

  function changeMembers(ids: string[]) {
    const known = new Map([...chosenPeople, ...options.people, ...(memberOptions ?? [])].map((person) => [person.id, person]));
    setChosenPeople(
      ids.flatMap((id) => {
        const person = known.get(id);
        return person ? [person] : [];
      }),
    );
    update("memberIds", ids);
  }

  function changeTeam(teamId: string) {
    update("teamId", teamId);
    if (onTeamChange) {
      setForm((previous) => ({ ...previous, projectManagerId: "", memberIds: [] }));
      setChosenPeople([]);
      onTeamChange(teamId);
    }
  }

  function update<K extends keyof CreateProjectFormState>(
    field: K,
    value: CreateProjectFormState[K],
  ) {
    setForm((previous) => ({ ...previous, [field]: value }));
    setErrors((previous) => (field in previous ? { ...previous, [field]: undefined } : previous));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const nextErrors = validateCreateProject(form, todayISO());
    setErrors(nextErrors);

    const firstInvalid = CREATE_PROJECT_FIELD_ORDER.find((field) => nextErrors[field]);
    if (firstInvalid) {
      (event.currentTarget.elements.namedItem(firstInvalid) as HTMLElement | null)?.focus();
      return;
    }
    onSubmit(form);
  }

  function control(field: CreateProjectField, required = true) {
    return { name: field, ...fieldControlProps(`project-${field}`, errors[field], required) };
  }

  const loadingLabel = optionsLoading ? "Loading…" : null;

  return (
    <form
      noValidate
      onSubmit={handleSubmit}
      className="fb-v2-task-form fb-v2-project-form"
      aria-label="Create project"
      aria-busy={submitting || undefined}
    >
      <FormField id="project-name" label="Project name" error={errors.name}>
        <input
          {...control("name")}
          className="fb-v2-task-input"
          placeholder="e.g. Wearable Companion App"
          maxLength={PROJECT_NAME_MAX_LENGTH}
          value={form.name}
          onChange={(event) => update("name", event.target.value)}
        />
      </FormField>

      <FormField id="project-teamId" label="Team" error={errors.teamId}>
        <div className="fb-v2-task-select">
          <select
            {...control("teamId")}
            className="fb-v2-task-input"
            value={form.teamId}
            onChange={(event) => changeTeam(event.target.value)}
          >
            <option value="">{loadingLabel ?? "e.g. Wearable Team 1"}</option>
            {options.teams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.label}
              </option>
            ))}
          </select>
          <ChevronDown size={16} aria-hidden="true" />
        </div>
      </FormField>

      <FormField
        id="project-description"
        label={
          <>
            Description <span className="normal-case">- optional</span>
          </>
        }
      >
        <textarea
          id="project-description"
          name="description"
          className="fb-v2-task-input fb-v2-task-textarea fb-v2-project-description"
          placeholder="e.g. Companion app for the wearable device"
          maxLength={PROJECT_DESCRIPTION_MAX_LENGTH}
          rows={3}
          value={form.description}
          onChange={(event) => update("description", event.target.value)}
        />
      </FormField>

      <div className="fb-v2-task-row">
        <FormField id="project-projectManagerId" label="Project manager">
          <div className="fb-v2-task-select">
            <select
              id="project-projectManagerId"
              name="projectManagerId"
              className="fb-v2-task-input"
              value={form.projectManagerId}
              onChange={(event) => update("projectManagerId", event.target.value)}
            >
              <option value="">{loadingLabel ?? "Choose a manager"}</option>
              {options.people.map((person) => (
                <option key={person.id} value={person.id}>
                  {person.label}
                </option>
              ))}
            </select>
            <ChevronDown size={16} aria-hidden="true" />
          </div>
        </FormField>

        <FormField id="project-targetDate" label="Target due date" error={errors.targetDate}>
          <input
            {...control("targetDate", false)}
            type="date"
            className="fb-v2-task-input"
            data-empty={form.targetDate === ""}
            min={todayISO()}
            value={form.targetDate}
            onChange={(event) => update("targetDate", event.target.value)}
          />
        </FormField>
      </div>

      <div className="fb-v2-task-row fb-v2-task-row--meta">
        <ChoiceGroup
          name="priority"
          legend="Priority"
          value={form.priority}
          options={PROJECT_PRIORITY_OPTIONS}
          onChange={(value) => update("priority", value)}
        />

        <div className="fb-v2-task-status">
          <FormField id="project-status" label="Status">
            <div className="fb-v2-task-select">
              <select
                id="project-status"
                name="status"
                className="fb-v2-task-input"
                data-tone={form.status}
                value={form.status}
                onChange={(event) => update("status", event.target.value as ProjectStatusApi)}
              >
                {PROJECT_STATUS_OPTIONS.map((status) => (
                  <option key={status.value} value={status.value}>
                    {status.label}
                  </option>
                ))}
              </select>
              <ChevronDown size={16} aria-hidden="true" />
            </div>
          </FormField>
        </div>
      </div>

      <MemberPicker
        label="Add members"
        options={memberOptions ?? options.people}
        selectedIds={form.memberIds}
        selectedOptions={chosenPeople}
        onChange={changeMembers}
        onSearchChange={onPeopleSearch}
        loading={peopleLoading}
        errorText={peopleMessage}
      />

      <div className="fb-v2-task-actions">
        <button type="button" className="fb-v2-task-btn" onClick={onCancel}>
          Cancel
        </button>
        <button
          type="submit"
          className="fb-v2-task-btn fb-v2-project-submit"
          disabled={submitting}
        >
          {submitting ? "Creating…" : "Create Project"}
        </button>
      </div>
    </form>
  );
}
