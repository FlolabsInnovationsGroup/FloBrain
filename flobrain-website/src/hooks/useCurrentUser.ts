"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchProfile, settingsKeys, type ProfileApi } from "@/lib/api/settings";

/**
 * The signed-in user from GET /api/profile/, shared by every screen through one
 * cache entry. The role flags only decide what the UI shows; every endpoint
 * still checks permissions itself.
 */
export function useCurrentUser(options: { enabled?: boolean } = {}) {
  return useQuery<ProfileApi>({
    queryKey: settingsKeys.profile,
    queryFn: fetchProfile,
    staleTime: 5 * 60_000,
    retry: false,
    enabled: options.enabled ?? true,
  });
}

/**
 * Whether to offer "Create Team". Hidden only when the backend says no, so the
 * button never disappears for an allowed user while the profile is loading;
 * the API refuses anyone else with a 403 message anyway.
 */
export function canCreateTeams(user: ProfileApi | undefined): boolean {
  return user?.can_create_teams !== false;
}

/** True when the user leads the given team (team id as number or numeric string). */
export function leadsTeam(user: ProfileApi | undefined, teamId: number | string | null | undefined): boolean {
  if (!user || teamId === null || teamId === undefined) return false;
  const id = typeof teamId === "number" ? teamId : Number(teamId);
  return Number.isInteger(id) && user.lead_team_ids.includes(id);
}
