/**
 * Notion integration (admin only; 403 for everyone else).
 *
 *   GET  /api/integrations/notion/status/
 *   POST /api/integrations/notion/sync/   body {full: boolean} → 202 queued
 */

import { apiClient } from "../axios";

export type NotionSourceApi = {
  source: string;
  last_started_at: string | null;
  last_success_at: string | null;
  last_full_sync_at: string | null;
  last_count: number;
  last_error: string;
};

export type NotionStatusApi = {
  enabled: boolean;
  sources: NotionSourceApi[];
  counts: {
    teams: number;
    members: number;
    members_linked_to_users: number;
    tasks: number;
  };
};

export type NotionSyncResultApi = { detail: string; full: boolean };

export const integrationKeys = {
  notionStatus: ["integrations", "notion", "status"] as const,
};

export async function fetchNotionStatus(): Promise<NotionStatusApi> {
  const { data } = await apiClient.get<NotionStatusApi>("/api/integrations/notion/status/");
  return data;
}

export async function triggerNotionSync(full: boolean): Promise<NotionSyncResultApi> {
  const { data } = await apiClient.post<NotionSyncResultApi>("/api/integrations/notion/sync/", { full });
  return data;
}
