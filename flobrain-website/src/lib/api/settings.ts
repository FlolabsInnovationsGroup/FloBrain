/**
 * Account settings: profile, preference presets and the caller's preferences.
 *
 *   GET/PATCH              /api/profile/
 *   GET/POST               /api/settings/preferences/
 *   PATCH/DELETE           /api/settings/preferences/{id}/
 *   GET                    /api/settings/presets/
 *
 * Errors: use apiErrorMessage / apiFieldErrors from ./common.
 */

import { apiClient } from "../axios";

// ─── Profile ──────────────────────────────────────────────────────────────────

export type ProfileApi = {
  id: string;
  fullName: string;
  email: string;
  designation: string;
  specialization: string;
  /** Role names, e.g. ["admin"]. For showing/hiding UI only; the API enforces access. */
  roles: string[];
  is_admin: boolean;
  is_team_lead: boolean;
  /** Ids of the teams the user leads. */
  lead_team_ids: number[];
  /** Admins and admin-approved team leads may create teams (POST /api/teams/ checks it). */
  can_create_teams?: boolean;
  /** False until the user opens the confirmation link sent by email. */
  email_verified?: boolean;
};

/** Backend limits (users/serializers.py ProfileSerializer). */
export const PROFILE_LIMITS = { fullName: 150, specialization: 100 } as const;

export type ProfileUpdate = {
  fullName?: string;
  email?: string;
  specialization?: string;
};

export const settingsKeys = {
  profile: ["settings", "profile"] as const,
  preferences: ["settings", "preferences"] as const,
  presets: ["settings", "presets"] as const,
};

export async function fetchProfile(): Promise<ProfileApi> {
  const { data } = await apiClient.get<ProfileApi>("/api/profile/");
  return data;
}

export async function updateProfile(body: ProfileUpdate): Promise<ProfileApi> {
  const { data } = await apiClient.patch<ProfileApi>("/api/profile/", body);
  return data;
}

// ─── Preferences ──────────────────────────────────────────────────────────────

export type PresetApi = {
  id: string;
  name: string | null;
  description: string | null;
  settings: Record<string, unknown>;
};

export type PreferenceApi = {
  id: string;
  preset: string | null;
  /** The linked preset (read-only), null when no preset is set. */
  preset_detail: PresetApi | null;
  overrides: Record<string, unknown>;
  updated_at: string;
};

export type PreferenceWrite = {
  preset?: string | null;
  overrides?: Record<string, unknown>;
};

export async function fetchPresets(): Promise<PresetApi[]> {
  const { data } = await apiClient.get<PresetApi[]>("/api/settings/presets/");
  return data;
}

export async function fetchPreferences(): Promise<PreferenceApi[]> {
  const { data } = await apiClient.get<PreferenceApi[]>("/api/settings/preferences/");
  return data;
}

export async function createPreference(body: PreferenceWrite): Promise<PreferenceApi> {
  const { data } = await apiClient.post<PreferenceApi>("/api/settings/preferences/", body);
  return data;
}

export async function updatePreference(id: string, body: PreferenceWrite): Promise<PreferenceApi> {
  const { data } = await apiClient.patch<PreferenceApi>(
    `/api/settings/preferences/${encodeURIComponent(id)}/`,
    body
  );
  return data;
}

export async function deletePreference(id: string): Promise<void> {
  await apiClient.delete(`/api/settings/preferences/${encodeURIComponent(id)}/`);
}
