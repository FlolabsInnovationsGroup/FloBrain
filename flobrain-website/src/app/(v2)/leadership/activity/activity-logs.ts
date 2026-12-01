import {
  ACTIVITY_TYPES,
  type ActivityFilterOption,
  type ActivityFilterOptions,
  type ActivityFilterState,
  type ActivityLog,
  type ActivityLogApi,
  type ActivitySummary,
  type PaginationItem,
} from "./types";

export const ACTIVITY_PAGE_SIZE = 7;

export const EMPTY_ACTIVITY_FILTERS: ActivityFilterState = {
  userId: "",
  activityType: "",
  projectId: "",
  teamId: "",
};

// ─── Mapping ──────────────────────────────────────────────────────────────────

/** Whole minutes between two times, never negative. */
export function calculateDurationMinutes(start: Date, end: Date): number {
  return Math.max(0, Math.round((end.getTime() - start.getTime()) / 60_000));
}

export function mapActivityLog(api: ActivityLogApi): ActivityLog {
  const startedAt = new Date(api.started_at);
  const endedAt = api.ended_at ? new Date(api.ended_at) : null;
  return {
    id: api.id,
    userId: api.user_id,
    userName: api.user_name,
    userRole: api.user_role,
    activityType: api.activity_type,
    description: api.description,
    projectId: api.project_id,
    projectName: api.project_name,
    teamId: api.team_id,
    teamName: api.team_name,
    startedAt,
    endedAt,
    durationMinutes:
      api.duration_minutes ?? (endedAt ? calculateDurationMinutes(startedAt, endedAt) : null),
    createdAt: new Date(api.created_at),
  };
}

// ─── Formatting ───────────────────────────────────────────────────────────────

const timeFormat = new Intl.DateTimeFormat("en-US", { hour: "numeric", minute: "2-digit" });
const dateFormat = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
});

/** Splits a time into "10:24" and "AM" without relying on ICU's spacing characters. */
function clockParts(date: Date): { clock: string; period: string } {
  const parts = timeFormat.formatToParts(date);
  const value = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value ?? "";
  return { clock: `${value("hour")}:${value("minute")}`, period: value("dayPeriod") };
}

/** "10:24 – 10:40 AM", "11:50 AM – 12:10 PM", or "10:24 AM" with no end. */
export function formatTimeRange(start: Date, end: Date | null): string {
  const from = clockParts(start);
  if (!end) return `${from.clock} ${from.period}`;
  const to = clockParts(end);
  if (from.period === to.period) return `${from.clock} – ${to.clock} ${to.period}`;
  return `${from.clock} ${from.period} – ${to.clock} ${to.period}`;
}

/** "May 29, 2026" */
export function formatActivityDate(date: Date): string {
  return dateFormat.format(date);
}

/** "1 Min", "16 Mins", "1 Hr", "2 Hrs 5 Mins", or "—" when unknown. */
export function formatDuration(minutes: number | null): string {
  if (minutes === null) return "—";
  if (minutes < 1) return "< 1 Min";
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  const minLabel = `${mins} ${mins === 1 ? "Min" : "Mins"}`;
  if (hours === 0) return minLabel;
  const hourLabel = `${hours} ${hours === 1 ? "Hr" : "Hrs"}`;
  return mins === 0 ? hourLabel : `${hourLabel} ${minLabel}`;
}

/** Summary card values are shown with at least two digits ("08"). */
export function formatSummaryValue(value: number): string {
  return String(value).padStart(2, "0");
}

// ─── Summary ──────────────────────────────────────────────────────────────────

function isSameLocalDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

/** Totals for the summary cards, over all activity (not the filtered view). */
export function summarizeActivity(logs: readonly ActivityLog[], now: Date): ActivitySummary {
  const today = logs.filter((log) => isSameLocalDay(log.startedAt, now));
  return {
    totalActivities: logs.length,
    todaysActivities: today.length,
    usersActiveToday: new Set(today.map((log) => log.userId)).size,
  };
}

// ─── Filtering ────────────────────────────────────────────────────────────────

export function filterActivityLogs(
  logs: readonly ActivityLog[],
  filters: ActivityFilterState,
): ActivityLog[] {
  return logs.filter(
    (log) =>
      (!filters.userId || log.userId === filters.userId) &&
      (!filters.activityType || log.activityType === filters.activityType) &&
      (!filters.projectId || log.projectId === filters.projectId) &&
      (!filters.teamId || log.teamId === filters.teamId),
  );
}

export function hasActiveFilters(filters: ActivityFilterState): boolean {
  return Object.values(filters).some(Boolean);
}

function uniqueOptions(entries: Array<[string | null, string | null]>): ActivityFilterOption[] {
  const byValue = new Map<string, string>();
  for (const [value, label] of entries) {
    if (value && label && !byValue.has(value)) byValue.set(value, label);
  }
  return [...byValue]
    .map(([value, label]) => ({ value, label }))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** Dropdown options taken from the loaded records. */
export function getActivityFilterOptions(logs: readonly ActivityLog[]): ActivityFilterOptions {
  return {
    users: uniqueOptions(logs.map((log) => [log.userId, log.userName])),
    activityTypes: ACTIVITY_TYPES.map((type) => ({ value: type, label: type })),
    projects: uniqueOptions(logs.map((log) => [log.projectId, log.projectName])),
    teams: uniqueOptions(logs.map((log) => [log.teamId, log.teamName])),
  };
}

// ─── Pagination ───────────────────────────────────────────────────────────────

export function getPageCount(totalItems: number, pageSize: number): number {
  return Math.max(1, Math.ceil(totalItems / pageSize));
}

export function clampPage(page: number, pageCount: number): number {
  return Math.min(Math.max(1, page), pageCount);
}

export function paginate<T>(items: readonly T[], page: number, pageSize: number): T[] {
  const start = (page - 1) * pageSize;
  return items.slice(start, start + pageSize);
}

/** 1-based "Showing X to Y" bounds; both 0 when there is nothing to show. */
export function getPageRange(
  page: number,
  pageSize: number,
  totalItems: number,
): { from: number; to: number } {
  if (totalItems === 0) return { from: 0, to: 0 };
  const from = (page - 1) * pageSize + 1;
  return { from, to: Math.min(page * pageSize, totalItems) };
}

/**
 * Page buttons with gaps, e.g. 8 pages on page 1 → 1 2 3 4 … 8.
 * Up to six pages are all shown.
 */
export function getPaginationItems(currentPage: number, pageCount: number): PaginationItem[] {
  if (pageCount <= 6) return Array.from({ length: pageCount }, (_, i) => i + 1);
  if (currentPage <= 3) return [1, 2, 3, 4, "ellipsis", pageCount];
  if (currentPage >= pageCount - 2) {
    return [1, "ellipsis", pageCount - 3, pageCount - 2, pageCount - 1, pageCount];
  }
  return [1, "ellipsis", currentPage - 1, currentPage, currentPage + 1, "ellipsis", pageCount];
}
