"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { isAxiosError } from "axios";

import { useDirectorySearch } from "@/components/v2/form/useDirectorySearch";
import { DesignScrollbar } from "@/components/v2/tasks/DesignScrollbar";
import { toCreateProjectPayload, type CreateProjectFormState } from "@/lib/projects";
import { createProject, projectsKeys } from "@/lib/api/projects";
import { fetchTeams, teamsKeys, type TeamApi } from "@/lib/api/teams";
import type { DirectoryUserApi } from "@/lib/api/users";
import type { TaskOption } from "@/types/task";
import { CreateProjectForm, type CreateProjectOptions } from "./CreateProjectForm";

const ALERT_CLASS =
  "mb-4 rounded border border-[var(--fb-v2-task-error)] px-3 py-2 text-[0.8125rem] text-[var(--fb-v2-task-text)]";

function toTeamOptions(teams: readonly TeamApi[]): TaskOption[] {
  return teams.map((team) => ({ id: String(team.id), label: team.name }));
}

function toPeopleOptions(users: readonly DirectoryUserApi[]): TaskOption[] {
  return users.map((user) => ({ id: user.id, label: user.name }));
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
 * Create Project page content. Loads teams, then the chosen team's people
 * (GET /api/users/?team_id=, the backend only accepts team members), and
 * saves with POST /api/projects/.
 */
export function CreateProjectScreen() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [teamId, setTeamId] = useState("");
  const [peopleQuery, setPeopleQuery] = useState("");

  const teamsQuery = useQuery({ queryKey: teamsKeys.all, queryFn: fetchTeams });
  const numericTeam = teamId ? Number(teamId) : undefined;
  // Manager dropdown: everyone on the team. Member picker: debounced search.
  const teamPeople = useDirectorySearch("", { teamId: numericTeam, enabled: Boolean(teamId) });
  const memberSearch = useDirectorySearch(peopleQuery, { teamId: numericTeam, enabled: Boolean(teamId) });

  const options = useMemo<CreateProjectOptions>(
    () => ({
      teams: toTeamOptions(teamsQuery.data ?? []),
      people: toPeopleOptions(teamId ? teamPeople.users : []),
    }),
    [teamsQuery.data, teamPeople.users, teamId],
  );
  const pickerPeople = useMemo(
    () => toPeopleOptions(teamId ? memberSearch.users : []),
    [memberSearch.users, teamId],
  );

  const mutation = useMutation({
    mutationFn: createProject,
    onSuccess: async (project) => {
      await queryClient.invalidateQueries({ queryKey: projectsKeys.all });
      await queryClient.invalidateQueries({ queryKey: teamsKeys.all });
      router.push(`/leadership/projects/${project.id}`);
    },
  });

  const lookupFailed = teamsQuery.isError || teamPeople.isError;

  function handleSubmit(form: CreateProjectFormState) {
    mutation.mutate(toCreateProjectPayload(form));
  }

  let peopleMessage: string | undefined;
  if (!teamId) peopleMessage = "Choose a team first.";
  else if (memberSearch.isError) peopleMessage = "Couldn't load the team's people.";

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
        {teamsQuery.isSuccess && teamsQuery.data.length === 0 ? (
          <p role="status" className={ALERT_CLASS}>
            You aren&apos;t on any team yet. Create a team first; only team leads can create
            projects.
          </p>
        ) : null}
        {mutation.isError ? (
          <p role="alert" className={ALERT_CLASS}>
            {describeCreateProjectError(mutation.error)}
          </p>
        ) : null}
        <CreateProjectForm
          options={options}
          memberOptions={pickerPeople}
          optionsLoading={teamsQuery.isPending}
          submitting={mutation.isPending}
          onTeamChange={(id) => {
            setTeamId(id);
            setPeopleQuery("");
          }}
          onPeopleSearch={setPeopleQuery}
          peopleLoading={memberSearch.isLoading || memberSearch.isDebouncing}
          peopleMessage={peopleMessage}
          onSubmit={handleSubmit}
          onCancel={() => router.back()}
        />
      </DesignScrollbar>
    </div>
  );
}
