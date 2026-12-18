/**
 * User directory: GET /api/users/?search=&team_id=&role=&page=&page_size=
 * Used by every people picker (task assignees, meeting invitees, chat members,
 * team members). The backend limits who each caller can see.
 */

import { apiClient } from "../axios";
import type { Paginated } from "./common";

export type TeamRole = "lead" | "member" | "intern";

export type DirectoryUserApi = {
  id: string;
  name: string;
  handle: string;
  initials: string;
  online: boolean;
  email: string;
  designation: string;
  specialization: string;
  notion_role: string;
  teams: { id: number; name: string; role: TeamRole }[];
};

export type DirectoryQuery = {
  search?: string;
  team_id?: number;
  role?: TeamRole;
  page?: number;
  page_size?: number;
};

export const usersKeys = {
  all: ["users"] as const,
  directory: (query: DirectoryQuery) => ["users", "directory", query] as const,
};

export async function fetchUserDirectory(query: DirectoryQuery = {}): Promise<Paginated<DirectoryUserApi>> {
  const params: Record<string, string | number> = {};
  const search = query.search?.trim();
  if (search) params.search = search.slice(0, 100);
  if (query.team_id !== undefined) params.team_id = query.team_id;
  if (query.role) params.role = query.role;
  if (query.page) params.page = query.page;
  if (query.page_size) params.page_size = query.page_size;
  const { data } = await apiClient.get<Paginated<DirectoryUserApi>>("/api/users/", { params });
  return data;
}
