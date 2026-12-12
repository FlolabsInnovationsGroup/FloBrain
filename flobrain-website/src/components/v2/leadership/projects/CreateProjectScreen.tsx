"use client";

import { useMemo } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";

import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";
import { toCreateProjectPayload, type CreateProjectFormState } from "@/lib/projects";
import {
  createProject,
  fetchInterns,
  fetchTeams,
  v2Keys,
  type InternApi,
  type TeamApi,
} from "@/lib/v2-api";
import type { TaskOption } from "@/types/task";
import { CreateProjectForm, type CreateProjectOptions } from "./CreateProjectForm";

const ALERT_CLASS =
  "mb-4 rounded border border-[var(--fb-v2-task-error)] px-3 py-2 text-[0.8125rem] text-[var(--fb-v2-task-text)]";

function toTeamOptions(teams: readonly TeamApi[]): TaskOption[] {
  return teams.map((team) => ({ id: String(team.id), label: team.name }));
}

/** /api/interns/ returns one row per team membership, so a person can appear twice. */
function toPeopleOptions(interns: readonly InternApi[]): TaskOption[] {
  const byId = new Map<string, string>();
  for (const intern of interns) if (!byId.has(intern.id)) byId.set(intern.id, intern.name);
  return [...byId]
    .map(([id, label]) => ({ id, label }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** Turns an API failure into one readable sentence. */
export function describeCreateProjectError(error: unknown): string {
  if (isAxiosError(error)) {
    const status = error.response?.status;
    const data: unknown = error.response?.data;
    if (status === 401) return "Sign in to create a project.";
    if (data && typeof data === "object") {
      if ("detail" in data && typeof data.detail === "string") return data.detail;
      const first = Object.values(data).flat()[0];
      if (typeof first === "string") return first;
    }
    if (!error.response) return "Couldn't reach the server. Check your connection and try again.";
  }
  return "Couldn't create the project. Please try again.";
}

/**
 * Create Project page content. Loads teams and people, validates in the form,
 * then saves with POST /api/projects/ and returns to the project list.
 */
export function CreateProjectScreen() {
  const router = useRouter();
  const queryClient = useQueryClient();

  const teamsQuery = useQuery({ queryKey: v2Keys.teams, queryFn: fetchTeams });
  const internsQuery = useQuery({ queryKey: v2Keys.interns, queryFn: fetchInterns });

  const options = useMemo<CreateProjectOptions>(
    () => ({
      teams: toTeamOptions(teamsQuery.data ?? []),
      people: toPeopleOptions(internsQuery.data ?? []),
    }),
    [teamsQuery.data, internsQuery.data],
  );

  const mutation = useMutation({
    mutationFn: createProject,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: v2Keys.projects });
      router.push("/leadership/projects");
    },
  });

  const lookupFailed = teamsQuery.isError || internsQuery.isError;

  function handleSubmit(form: CreateProjectFormState) {
    mutation.mutate(toCreateProjectPayload(form));
  }

  return (
    <div className="fb-v2-task-page">
      <DesignScrollbar className="fb-v2-task-create-row" viewportClassName="fb-v2-task-card">
        {/* Like Create Task, the card has no visible title: Create Project is selected above. */}
        <h2 className="sr-only">Create Project</h2>
        {lookupFailed ? (
          <p role="alert" className={ALERT_CLASS}>
            Teams or members couldn&apos;t be loaded. Check that you&apos;re signed in and try
            again.
          </p>
        ) : null}
        {mutation.isError ? (
          <p role="alert" className={ALERT_CLASS}>
            {describeCreateProjectError(mutation.error)}
          </p>
        ) : null}
        <CreateProjectForm
          options={options}
          optionsLoading={teamsQuery.isPending || internsQuery.isPending}
          submitting={mutation.isPending}
          onSubmit={handleSubmit}
          onCancel={() => router.back()}
        />
      </DesignScrollbar>
    </div>
  );
}
