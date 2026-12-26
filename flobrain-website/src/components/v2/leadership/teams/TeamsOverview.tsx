"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { EmptyState, NoPermissionState } from "@/components/states";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import { fetchTeams, teamsKeys, type TeamApi } from "@/lib/api/teams";
import { canCreateTeams, useCurrentUser } from "@/hooks/useCurrentUser";
import { TeamCard } from "./TeamCard";
import type { Team } from "./types";

import "./teams.css";

export function mapTeam(t: TeamApi): Team {
  return {
    id: String(t.id),
    name: t.name,
    lead: t.lead,
    description: t.description ?? "",
    progress: t.progress,
    memberCount: t.member_count,
    completedTasks: t.completed_tasks,
    totalTasks: t.total_tasks,
  };
}

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <main className="fb-teams-page h-full w-full px-[var(--fb-teams-margin)] py-4 md:py-3">
      <div className="mx-auto w-full max-w-[1200px]">{children}</div>
    </main>
  );
}

export function TeamsOverview() {
  const { data: user } = useCurrentUser();
  const { data, isPending, isError, error, refetch } = useQuery({
    queryKey: teamsKeys.all,
    queryFn: fetchTeams,
  });

  if (isPending) {
    return (
      <Shell>
        <p className="fb-teams-status text-sm text-center" role="status">
          Loading teams…
        </p>
      </Shell>
    );
  }

  if (isError) {
    if (apiErrorStatus(error) === 403) {
      return (
        <Shell>
          <NoPermissionState description="You don't have permission to view teams." />
        </Shell>
      );
    }
    return (
      <Shell>
        <div className="fb-teams-status-block" role="alert">
          <p>{apiErrorMessage(error, "Couldn't load teams.")}</p>
          <button type="button" className="fb-teams-btn" onClick={() => void refetch()}>
            Try again
          </button>
        </div>
      </Shell>
    );
  }

  const teams = data.map(mapTeam);

  return (
    <Shell>
      {teams.length === 0 ? (
        <>
          <EmptyState
            icon={Users}
            title="No teams yet"
            description="Teams you lead or belong to will appear here."
          />
          {canCreateTeams(user) && (
            <p className="text-center">
              <Link href="/leadership/teams/new" className="fb-teams-btn">
                Create a team
              </Link>
            </p>
          )}
        </>
      ) : (
        <div className="grid grid-cols-1 items-stretch gap-6 md:grid-cols-2 lg:grid-cols-3">
          {teams.map((team) => (
            <TeamCard key={team.id} team={team} />
          ))}
        </div>
      )}
    </Shell>
  );
}
