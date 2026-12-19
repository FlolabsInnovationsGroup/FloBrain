"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { NoPermissionState } from "@/components/states";
import { apiErrorMessage, apiErrorStatus } from "@/lib/api/common";
import {
  fetchMyUserId,
  fetchTeam,
  isTeamLead,
  teamsKeys,
  type TeamDetailApi,
} from "@/lib/api/teams";
import { TeamDetails } from "./TeamDetails";
import type { TeamDetail } from "./types";

import "./teams.css";

export function mapTeamDetail(t: TeamDetailApi): TeamDetail {
  return {
    id: String(t.id),
    name: t.name,
    lead: t.lead,
    description: t.description ?? "",
    department: t.department ?? "",
    progress: t.progress,
    memberCount: t.member_count,
    completedTasks: t.completed_tasks,
    totalTasks: t.total_tasks,
    blockers: t.blockers,
    activeProjects: t.active_projects,
    activeInterns: t.active_interns,
    members: (t.members ?? []).map((member) => ({
      userId: member.user_id,
      name: member.user_name,
      role: member.role,
    })),
    projects: (t.projects ?? []).map((p) => ({
      id: String(p.id),
      name: p.name,
      activeTasks: p.active_tasks,
      closedTasks: p.closed_tasks,
      activeInterns: p.active_interns,
      progress: p.progress,
    })),
  };
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-full w-full flex-col items-center justify-center gap-3 p-8 text-center">
      {children}
    </div>
  );
}

export function TeamDetailClient({ id }: { id: string }) {
  const teamQuery = useQuery({
    queryKey: teamsKeys.detail(id),
    queryFn: () => fetchTeam(id),
    retry: false,
  });
  const meQuery = useQuery({ queryKey: teamsKeys.me, queryFn: fetchMyUserId, staleTime: Infinity });

  if (teamQuery.isPending) {
    return (
      <Centered>
        <p className="fb-teams-status text-sm" role="status">
          Loading team…
        </p>
      </Centered>
    );
  }

  if (teamQuery.isError) {
    const status = apiErrorStatus(teamQuery.error);
    if (status === 403) return <NoPermissionState description="You don't have access to this team." />;
    return (
      <Centered>
        <p className="fb-teams-feedback" role="alert">
          {status === 404
            ? "Team not found, or you're not a member of it."
            : apiErrorMessage(teamQuery.error, "Failed to load team details.")}
        </p>
        <Link href="/leadership/teams" className="fb-teams-btn">
          Back to Teams
        </Link>
      </Centered>
    );
  }

  return (
    <TeamDetails
      team={mapTeamDetail(teamQuery.data)}
      currentUserId={meQuery.data}
      canManage={isTeamLead(teamQuery.data, meQuery.data)}
    />
  );
}
