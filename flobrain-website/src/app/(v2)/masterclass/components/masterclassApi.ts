import { apiClient } from "@/lib/axios";

// Wire types for the Masterclass API (flobrain-core/backend/masterclasses).

export type MasterclassStatus = "not_started" | "in_progress" | "completed";

export type MasterclassApi = {
  notion_id: string;
  name: string;
  url: string;
};

export type MasterclassAssignmentApi = {
  /** null when the masterclass is only linked to the user's team in Notion (no row yet). */
  id: number | null;
  masterclass: MasterclassApi;
  assigned_by_name: string | null;
  due_date: string | null;
  status: MasterclassStatus;
  progress: number;
  completed_at: string | null;
  /** Only present on GET assigned-to-me; the PATCH response omits it. */
  assignment_source?: "explicit" | "notion_team";
};

export type AssignedMasterclassesResponse = {
  count: number;
  results: MasterclassAssignmentApi[];
};

export type MasterclassProgressPayload = {
  status: MasterclassStatus;
  progress: number;
};

export const masterclassKeys = {
  all: ["v2", "masterclasses"] as const,
  assignedToMe: ["v2", "masterclasses", "assigned-to-me"] as const,
  /**
   * Mutation key prefix for PATCH .../progress/. Shared by every row so the
   * page can tell (via useIsMutating) that a save is still in flight.
   */
  progress: ["v2", "masterclasses", "progress"] as const,
};

export const STATUS_LABEL: Record<MasterclassStatus, string> = {
  not_started: "Not started",
  in_progress: "In progress",
  completed: "Completed",
};

/**
 * The backend used to store "not started" / "in progress" with spaces and still
 * accepts them, so map any legacy spelling onto the current wire values.
 */
export function normalizeStatus(value: string): MasterclassStatus {
  const normalized = value.trim().toLowerCase().replace(/\s+/g, "_");
  if (normalized === "in_progress" || normalized === "completed") {
    return normalized;
  }
  return "not_started";
}

function normalizeAssignment(
  item: MasterclassAssignmentApi
): MasterclassAssignmentApi {
  return {
    ...item,
    status: normalizeStatus(item.status),
    progress: Math.max(0, Math.min(100, Math.round(item.progress ?? 0))),
  };
}

export async function fetchMasterclassesAssignedToMe(): Promise<AssignedMasterclassesResponse> {
  // Not paginated: the endpoint returns every masterclass assigned to the caller.
  const r = await apiClient.get<AssignedMasterclassesResponse>(
    "/api/masterclasses/assigned-to-me/"
  );
  const results = (r.data.results ?? []).map(normalizeAssignment);
  return { count: r.data.count ?? results.length, results };
}

export async function updateMasterclassProgress(
  notionId: string,
  payload: MasterclassProgressPayload
): Promise<MasterclassAssignmentApi> {
  const r = await apiClient.patch<MasterclassAssignmentApi>(
    `/api/masterclasses/${encodeURIComponent(notionId)}/progress/`,
    payload
  );
  return normalizeAssignment(r.data);
}

type ErrorLike = {
  response?: { status?: number; data?: { detail?: unknown } };
};

/**
 * Turns an API error into one readable sentence. A 400 carries `detail` as an
 * object of field -> messages (or non_field_errors); 401/403/404 carry a string.
 */
export function masterclassErrorMessage(error: unknown): string {
  const response = (error as ErrorLike | null)?.response;

  if (response?.status === 404) {
    return "This masterclass is no longer available.";
  }

  const detail = response?.data?.detail;

  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (detail && typeof detail === "object") {
    const fields = detail as Record<string, unknown>;
    const ordered = [
      fields.non_field_errors,
      ...Object.entries(fields)
        .filter(([key]) => key !== "non_field_errors")
        .map(([, value]) => value),
    ];

    for (const value of ordered) {
      const first = Array.isArray(value) ? value[0] : value;
      if (typeof first === "string" && first.trim()) return first;
    }
  }

  return "We couldn't save your progress. Please try again.";
}
