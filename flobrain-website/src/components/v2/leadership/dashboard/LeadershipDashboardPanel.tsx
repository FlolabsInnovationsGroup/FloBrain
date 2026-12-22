"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import DashboardOverview from "@/components/v2/DashboardOverview";
import { useLeadershipSearch } from "@/components/v2/LeadershipSearchContext";
import { fetchLeadershipSummary, leadershipKeys } from "@/lib/api/leadership";
import { ErrorBlock, LEAD_ONLY, LoadingBlock } from "./QueryStates";
import {
  summaryInterns,
  summaryMetrics,
  summaryMilestones,
  summaryNewTasks,
  summaryTeams,
} from "./summaryView";

/** Dashboard content for the V2 shell. The shared toolbar owns create links and search. */
export default function LeadershipDashboardPanel() {
  const { query, resultsRef } = useLeadershipSearch();
  const [teamId, setTeamId] = useState<number | undefined>(undefined);

  // The unfiltered summary also lists every team in scope (for the team picker).
  const all = useQuery({
    queryKey: leadershipKeys.summary(),
    queryFn: () => fetchLeadershipSummary(),
  });
  const filtered = useQuery({
    queryKey: leadershipKeys.summary(teamId),
    queryFn: () => fetchLeadershipSummary(teamId),
    enabled: teamId !== undefined,
  });
  const current = teamId === undefined ? all : filtered;
  const summary = current.data;
  const scopeTeams = all.data?.scope.teams ?? [];

  if (current.isPending) {
    return (
      <div className="fb-v2-dashboard">
        <LoadingBlock label="Loading dashboard" />
      </div>
    );
  }

  if (current.isError || !summary) {
    return (
      <div className="fb-v2-dashboard">
        <ErrorBlock
          error={current.error}
          onRetry={() => void current.refetch()}
          noPermission={LEAD_ONLY}
        />
      </div>
    );
  }

  return (
    <div className="fb-v2-dashboard">
      {scopeTeams.length > 1 && (
        <label className="flex items-center gap-2 self-end text-xs text-[var(--fb-v2-text-muted)]">
          Team
          <select
            className="fb-v2-input h-8 w-auto py-0"
            value={teamId ?? ""}
            onChange={(event) =>
              setTeamId(event.target.value ? Number(event.target.value) : undefined)
            }
          >
            <option value="">All my teams</option>
            {scopeTeams.map((team) => (
              <option key={team.id} value={team.id}>
                {team.name}
              </option>
            ))}
          </select>
        </label>
      )}

      <DashboardOverview
        ref={resultsRef}
        teams={summaryTeams(summary)}
        interns={summaryInterns(summary)}
        milestones={summaryMilestones(summary)}
        tasks={summaryNewTasks(summary)}
        metrics={summaryMetrics(summary)}
        search={query}
        showViewAll
      />
    </div>
  );
}
