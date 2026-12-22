/**
 * Teams API (backend: teams/views.py, teams/serializers.py).
 *
 *   GET    /api/teams/                          teams I belong to or created
 *   POST   /api/teams/                          create (creator joins as lead)
 *   GET    /api/teams/{id}/                     detail (members only, else 404)
 *   POST   /api/teams/{id}/members/             {user_id, role} (team leads only)
 *   DELETE /api/teams/{id}/members/{user_id}/   (team leads only, not themselves)
 *
 * Errors use the standard {"detail"} / {field: [msg]} shape; read them with
 * apiErrorMessage() from ./common.
 */

import { apiClient } from "../axios";
import type { TeamRole } from "./users";

export type { TeamRole };

/** Field limits from TeamCreateSerializer. */
export const TEAM_NAME_MAX_LENGTH = 255;
export const TEAM_DESCRIPTION_MAX_LENGTH = 2000;
export const TEAM_DEPARTMENT_MAX_LENGTH = 100;
export const TEAM_MAX_PEOPLE = 100;

export type TeamApi = {
  id: number;
  name: string;
  description: string | null;
  lead: string;
  member_count: number;
  progress: number;
  completed_tasks: number;
  total_tasks: number;
  created_at: string;
};

export type TeamMemberApi = {
  id: number;
  user_id: string;
  user_name: string;
  role: TeamRole;
  joined_at: string;
};

export type TeamProjectApi = {
  id: number;
  name: string;
  active_tasks: number;
  closed_tasks: number;
  active_interns: number;
  progress: number;
};

export type TeamHealthApi = "on_track" | "at_risk" | "blocked";

export type TeamDetailApi = TeamApi & {
  department: string;
  created_by: { id: string; name: string };
  members: TeamMemberApi[];
  blockers: number;
  active_interns: number;
  active_projects: number;
  projects: TeamProjectApi[];
  status: TeamHealthApi;
  status_label: string;
  updated_at: string;
};

export type CreateTeamPayload = {
  name: string;
  description?: string;
  department?: string;
  lead_id?: string | null;
  co_lead_id?: string | null;
  member_ids?: string[];
  intern_ids?: string[];
};

export type AddTeamMemberPayload = {
  user_id: string;
  role: TeamRole;
};

/** Same keys as v2Keys.teams / v2Keys.team so dashboards refresh too. */
export const teamsKeys = {
  all: ["v2", "teams"] as const,
  detail: (id: string | number) => ["v2", "teams", String(id)] as const,
  me: ["v2", "profile", "id"] as const,
};

export async function fetchTeams(): Promise<TeamApi[]> {
  const { data } = await apiClient.get<TeamApi[]>("/api/teams/");
  return data;
}

export async function fetchTeam(id: string | number): Promise<TeamDetailApi> {
  const { data } = await apiClient.get<TeamDetailApi>(`/api/teams/${encodeURIComponent(String(id))}/`);
  return data;
}

/** Creates the team and its people in one transaction. */
export async function createTeam(payload: CreateTeamPayload): Promise<TeamDetailApi> {
  const { data } = await apiClient.post<TeamDetailApi>("/api/teams/", payload);
  return data;
}

export async function addTeamMember(
  teamId: string | number,
  payload: AddTeamMemberPayload
): Promise<TeamDetailApi> {
  const { data } = await apiClient.post<TeamDetailApi>(
    `/api/teams/${encodeURIComponent(String(teamId))}/members/`,
    payload
  );
  return data;
}

export async function removeTeamMember(teamId: string | number, userId: string): Promise<void> {
  await apiClient.delete(
    `/api/teams/${encodeURIComponent(String(teamId))}/members/${encodeURIComponent(userId)}/`
  );
}

/** The signed-in user's id (GET /api/profile/), used to tell whether I lead a team. */
export async function fetchMyUserId(): Promise<string> {
  const { data } = await apiClient.get<{ id: string }>("/api/profile/");
  return data.id;
}

/** True when the user is a lead of the team. */
export function isTeamLead(team: Pick<TeamDetailApi, "members">, userId: string | undefined): boolean {
  if (!userId) return false;
  return team.members.some((member) => member.user_id === userId && member.role === "lead");
}

