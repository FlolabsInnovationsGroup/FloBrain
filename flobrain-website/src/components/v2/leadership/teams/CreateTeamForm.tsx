"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";

import { useDirectorySearch } from "@/components/v2/form/useDirectorySearch";
import {
  TEAM_DEPARTMENT_MAX_LENGTH,
  TEAM_DESCRIPTION_MAX_LENGTH,
  TEAM_MAX_PEOPLE,
  TEAM_NAME_MAX_LENGTH,
  createTeam,
  teamsKeys,
  type CreateTeamPayload,
} from "@/lib/api/teams";
import MemberMultiSelect from "./MemberMultiSelect";
import type { Member } from "./types";
import "./CreateTeamForm.css";
import { apiErrorMessage } from "@/lib/api/common";
import { NoPermissionState } from "@/components/states";
import { canCreateTeams, useCurrentUser } from "@/hooks/useCurrentUser";

type TeamForm = {
  name: string;
  department: string;
  description: string;
  leadId: string;
  coLeadId: string;
  members: Member[];
};

type FieldName = "name" | "department" | "leadId" | "coLeadId";
type FormErrors = Partial<Record<FieldName, string>>;

const emptyForm: TeamForm = {
  name: "",
  department: "",
  description: "",
  leadId: "",
  coLeadId: "",
  members: [],
};

export function validateTeamForm(form: TeamForm): FormErrors {
  const errors: FormErrors = {};
  if (!form.name.trim()) errors.name = "Enter a team name.";
  else if (form.name.trim().length > TEAM_NAME_MAX_LENGTH)
    errors.name = `Use at most ${TEAM_NAME_MAX_LENGTH} characters.`;
  if (!form.department.trim()) errors.department = "Enter a department.";
  else if (form.department.trim().length > TEAM_DEPARTMENT_MAX_LENGTH)
    errors.department = `Use at most ${TEAM_DEPARTMENT_MAX_LENGTH} characters.`;
  if (!form.leadId) errors.leadId = "Choose a team lead.";
  if (form.coLeadId && form.coLeadId === form.leadId) {
    errors.coLeadId = "The co-lead must be a different person from the team lead.";
  }
  return errors;
}

/** Body for POST /api/teams/. The backend adds the creator as a lead. */
export function toCreateTeamPayload(form: TeamForm): CreateTeamPayload {
  const description = form.description.trim();
  return {
    name: form.name.trim(),
    department: form.department.trim(),
    ...(description ? { description } : {}),
    lead_id: form.leadId || null,
    co_lead_id: form.coLeadId || null,
    member_ids: form.members.map((member) => member.id),
  };
}

type FieldProps = {
  id: string;
  label: ReactNode;
  error?: string;
  children: ReactNode;
};

function Field({ id, label, error, children }: FieldProps) {
  return (
    <div>
      <label htmlFor={id} className="fb-v2-label fb-v2-form-label">
        {label}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} className="fb-v2-field-error">
          {error}
        </p>
      )}
    </div>
  );
}

export default function CreateTeamForm() {
  const { data: currentUser } = useCurrentUser();
  const [form, setForm] = useState<TeamForm>(emptyForm);
  const [errors, setErrors] = useState<FormErrors>({});
  const [memberQuery, setMemberQuery] = useState("");
  const router = useRouter();
  const queryClient = useQueryClient();

  // Lead / co-lead options: the first page of people the caller may see.
  const leaders = useDirectorySearch("");
  const memberSearch = useDirectorySearch(memberQuery);

  const mutation = useMutation({
    mutationFn: createTeam,
    onSuccess: async (team) => {
      await queryClient.invalidateQueries({ queryKey: teamsKeys.all });
      router.push(`/leadership/teams/${team.id}`);
    },
  });

  function update<K extends keyof TeamForm>(field: K, value: TeamForm[K]) {
    setForm((previous) => ({ ...previous, [field]: value }));
    setErrors((previous) => ({ ...previous, [field]: undefined }));
    if (mutation.isError) mutation.reset();
  }

  // Shared accessibility props so screen readers announce each field's error.
  function errorProps(field: FieldName) {
    return {
      name: field,
      "aria-invalid": errors[field] ? true : undefined,
      "aria-describedby": errors[field] ? `team-${field}-error` : undefined,
    };
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (mutation.isPending) return;
    const nextErrors = validateTeamForm(form);
    setErrors(nextErrors);

    const firstInvalid = (Object.keys(nextErrors) as FieldName[])[0];
    if (firstInvalid) {
      (event.currentTarget.elements.namedItem(firstInvalid) as HTMLElement | null)?.focus();
      return;
    }

    mutation.mutate(toCreateTeamPayload(form));
  }

  const memberOptions = leaders.users.map((member) => (
    <option key={member.id} value={member.id}>
      {member.name}
    </option>
  ));
  const leaderPlaceholder = leaders.isLoading && leaders.users.length === 0 ? "Loading people…" : null;

  if (!canCreateTeams(currentUser)) {
    return (
      <NoPermissionState description="Only admins and team leads approved by an admin can create teams. Ask an admin if you need to set up a team." />
    );
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="fb-v2-form-card">
      <Field id="team-name" label="Team name" error={errors.name}>
        <input
          id="team-name"
          {...errorProps("name")}
          aria-required="true"
          className="fb-v2-input fb-v2-form-input"
          placeholder="e.g. Wearable Team 1"
          maxLength={TEAM_NAME_MAX_LENGTH}
          value={form.name}
          onChange={(event) => update("name", event.target.value)}
        />
      </Field>

      <Field id="team-department" label="Department" error={errors.department}>
        <input
          id="team-department"
          {...errorProps("department")}
          aria-required="true"
          className="fb-v2-input fb-v2-form-input"
          placeholder="e.g. Engineering"
          maxLength={TEAM_DEPARTMENT_MAX_LENGTH}
          value={form.department}
          onChange={(event) => update("department", event.target.value)}
        />
      </Field>

      <Field
        id="team-description"
        label={
          <>
            Description <span className="normal-case">- optional</span>
          </>
        }
      >
        <textarea
          id="team-description"
          name="description"
          className="fb-v2-input fb-v2-form-input fb-v2-textarea"
          placeholder="e.g. Builds the wearable companion app"
          maxLength={TEAM_DESCRIPTION_MAX_LENGTH}
          value={form.description}
          onChange={(event) => update("description", event.target.value)}
        />
      </Field>

      <div className="fb-v2-field-grid">
        <Field id="team-leadId" label="Assign leadership" error={errors.leadId}>
          <div className="fb-v2-select">
            <select
              id="team-leadId"
              {...errorProps("leadId")}
              aria-required="true"
              className="fb-v2-input fb-v2-form-input fb-v2-select-input"
              value={form.leadId}
              onChange={(event) => update("leadId", event.target.value)}
            >
              <option value="">{leaderPlaceholder ?? "Select team lead"}</option>
              {memberOptions}
            </select>
            <ChevronDown size={16} className="fb-v2-select-icon" aria-hidden="true" />
          </div>
        </Field>

        <Field id="team-coLeadId" label="Assign co-lead" error={errors.coLeadId}>
          <div className="fb-v2-select">
            <select
              id="team-coLeadId"
              {...errorProps("coLeadId")}
              className="fb-v2-input fb-v2-form-input fb-v2-select-input"
              value={form.coLeadId}
              onChange={(event) => update("coLeadId", event.target.value)}
            >
              <option value="">{leaderPlaceholder ?? "No co-lead"}</option>
              {memberOptions}
            </select>
            <ChevronDown size={16} className="fb-v2-select-icon" aria-hidden="true" />
          </div>
        </Field>
      </div>

      <MemberMultiSelect
        id="team-members"
        label="Add members"
        members={memberSearch.users.map((user) => ({ id: user.id, name: user.name }))}
        selected={form.members}
        onChange={(members) => update("members", members.slice(0, TEAM_MAX_PEOPLE))}
        query={memberQuery}
        onQueryChange={setMemberQuery}
        loading={memberSearch.isLoading || memberSearch.isDebouncing}
        errorText={memberSearch.isError ? apiErrorMessage(memberSearch.error, "Couldn't load people.") : undefined}
      />

      {leaders.isError && (
        <p role="alert" className="fb-v2-field-error">
          {apiErrorMessage(leaders.error, "Couldn't load people. Check that you're signed in.")}
        </p>
      )}
      {mutation.isError && (
        <p role="alert" className="fb-v2-field-error">
          {apiErrorMessage(mutation.error, "Couldn't create the team. Please try again.")}
        </p>
      )}

      <div className="fb-v2-form-actions">
        <Link href="/leadership/dashboard" className="fb-v2-btn-ghost fb-v2-form-button">
          Cancel
        </Link>
        <button
          type="submit"
          className="fb-v2-btn-primary fb-v2-form-button"
          disabled={mutation.isPending}
          aria-busy={mutation.isPending || undefined}
        >
          {mutation.isPending ? "Creating…" : "Create Team"}
        </button>
      </div>
    </form>
  );
}
