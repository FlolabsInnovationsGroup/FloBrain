"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";

import type { CreateTaskInput } from "@/types/task";
import { apiErrorMessage } from "@/lib/api/common";
import { createBoardTask, fetchTaskFormProjects, tasksKeys } from "@/lib/api/tasks";
import { fetchUserDirectory, usersKeys } from "@/lib/api/users";
import { toTaskWritePayload, type TaskFormOptions, type TaskPersonOption } from "@/lib/tasks";
import { fetchTeams, v2Keys } from "@/lib/v2-api";
import { CreateTaskForm } from "./CreateTaskForm";
import { DesignScrollbar } from "./DesignScrollbar";

import "./CreateTaskForm.css";

/** Members of every team the user belongs to, tagged with their team ids. */
function mergePeople(
  pages: readonly { teamId: number; people: readonly { id: string; name: string }[] }[]
): TaskPersonOption[] {
  const byId = new Map<string, { label: string; teamIds: string[] }>();
  for (const page of pages) {
    for (const person of page.people) {
      const entry = byId.get(person.id) ?? { label: person.name, teamIds: [] };
      entry.teamIds.push(String(page.teamId));
      byId.set(person.id, entry);
    }
  }
  return Array.from(byId, ([id, entry]) => ({
    id,
    label: entry.label,
    teamIds: entry.teamIds,
  })).sort((a, b) => a.label.localeCompare(b.label));
}

/**
 * Create Task page content: loads teams, projects and team members, and saves the task on
 * the chosen team's board (POST /api/tasks/teams/{team_id}/tasks/).
 */
export function CreateTaskScreen() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [error, setError] = useState("");

  const teamsQuery = useQuery({ queryKey: v2Keys.teams, queryFn: fetchTeams });
  const projectsQuery = useQuery({
    queryKey: tasksKeys.formProjects,
    queryFn: fetchTaskFormProjects,
  });
  const teams = useMemo(() => teamsQuery.data ?? [], [teamsQuery.data]);

  const memberQueries = useQueries({
    queries: teams.map((team) => {
      const query = { team_id: team.id, page_size: 100 };
      return {
        queryKey: usersKeys.directory(query),
        queryFn: () => fetchUserDirectory(query),
      };
    }),
  });

  const memberPages = memberQueries.map((query, index) => ({
    teamId: teams[index]?.id ?? 0,
    people: query.data?.results ?? [],
  }));

  const options: TaskFormOptions = {
    teams: teams.map((team) => ({ id: String(team.id), label: team.name })),
    projects: (projectsQuery.data ?? []).map((project) => ({
      id: String(project.id),
      label: project.name,
      teamId: String(project.team_id),
      projectManagerId: project.team_lead_id ?? undefined,
    })),
    people: mergePeople(memberPages),
  };

  const create = useMutation({
    mutationFn: (input: CreateTaskInput) =>
      createBoardTask({ kind: "team", teamId: Number(input.teamId) }, toTaskWritePayload(input)),
    onSuccess: (task) => {
      void queryClient.invalidateQueries({ queryKey: tasksKeys.all });
      void queryClient.invalidateQueries({ queryKey: ["v2", "tasks"] });
      router.push(`/leadership/tasks/${task.id}`);
    },
    onError: (err) => setError(apiErrorMessage(err, "The task could not be created.")),
  });

  const loading = teamsQuery.isLoading || projectsQuery.isLoading;
  const loadError = teamsQuery.error ?? projectsQuery.error;

  return (
    <div className="fb-v2-task-page">
      <DesignScrollbar className="fb-v2-task-create-row" viewportClassName="fb-v2-task-card">
        {/* Figma form card has no inner title — Create Task is selected in the action row above. */}
        <h2 className="sr-only">Create Task</h2>
        {loading ? (
          <p role="status" className="fb-v2-task-notice">
            Loading teams and projects…
          </p>
        ) : null}
        {loadError ? (
          <p role="alert" className="fb-v2-task-notice">
            {apiErrorMessage(loadError, "Teams and projects could not be loaded.")}
          </p>
        ) : null}
        {!loading && !loadError && teams.length === 0 ? (
          <p role="status" className="fb-v2-task-notice">
            You need to be on a team before you can create team tasks.
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="fb-v2-task-notice">
            {error}
          </p>
        ) : null}
        <CreateTaskForm
          options={options}
          submitting={create.isPending}
          onSubmit={(input) => {
            setError("");
            create.mutate(input);
          }}
          onCancel={() => router.back()}
        />
      </DesignScrollbar>
    </div>
  );
}
