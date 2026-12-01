import { createMockActivityLogs } from "./mockData";
import type { ActivityLogApi } from "./types";

export const activityKeys = {
  logs: ["v2", "activity", "logs"] as const,
};

/**
 * Activity logs for the Leadership "Time & Activity Log" page.
 *
 * BACKEND TODO: there is no activity endpoint yet (`/api/time/entries/` only
 * returns the signed-in user's own timer entries). When `GET /api/activity/`
 * exists, move this into `src/lib/v2-api.ts` as:
 *
 *   const r = await apiClient.get<ActivityLogApi[]>("/api/activity/");
 *   return r.data;
 *
 * Filtering and pagination run on the client today; switch them to query
 * params if the log grows large.
 */
export async function fetchActivityLogs(): Promise<ActivityLogApi[]> {
  return createMockActivityLogs(new Date());
}
