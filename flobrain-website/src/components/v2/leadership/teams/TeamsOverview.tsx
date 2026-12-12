"use client";

import { useQuery } from "@tanstack/react-query";
import { Users } from "lucide-react";
import { EmptyState } from "@/components/states";
import { TeamCard } from "./TeamCard";
import { fetchTeams, v2Keys, type TeamApi } from "@/lib/v2-api";
import { getMockTeams } from "./mockData";
import type { Team } from "./types";

import "./teams.css";

function mapTeam(t: TeamApi): Team {
  return {
    id: String(t.id),
    name: t.name,
    lead: t.lead,
    description: t.description,
    progress: t.progress,
    memberCount: t.member_count,
    completedTasks: t.completed_tasks,
    totalTasks: t.total_tasks,
  };
}

export function TeamsOverview() {
  const { data, isLoading } = useQuery({
    queryKey: v2Keys.teams,
    queryFn: fetchTeams,
  });

  const apiTeams = (data ?? []).map(mapTeam);
  // Fall back to sample teams when the API is unavailable or returns nothing.
  const teams = !isLoading && apiTeams.length === 0 ? getMockTeams() : apiTeams;

  if (isLoading) {
    return (
      <main className="fb-teams-page h-full w-full px-[var(--fb-teams-margin)] py-4 md:py-5">
        <div className="mx-auto w-full max-w-[1200px]">
          <p className="text-sm text-center" style={{ color: "var(--fb-v2-text-muted)" }}>
            Loading teams…
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="fb-teams-page h-full w-full px-[var(--fb-teams-margin)] py-4 md:py-3">
      <div className="mx-auto w-full max-w-[1200px]">
        {teams.length === 0 ? (
          <EmptyState
            icon={Users}
            title="No teams yet"
            description="Teams you belong to will appear here once they are created."
          />
        ) : (
          <div className="grid grid-cols-1 items-stretch gap-6 md:grid-cols-2 lg:grid-cols-3">
            {teams.map((team) => (
              <TeamCard key={team.id} team={team} />
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
