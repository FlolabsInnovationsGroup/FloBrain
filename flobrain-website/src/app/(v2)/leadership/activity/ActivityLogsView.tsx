"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  ACTIVITY_PAGE_SIZE,
  EMPTY_ACTIVITY_FILTERS,
  clampPage,
  filterActivityLogs,
  getActivityFilterOptions,
  getPageCount,
  hasActiveFilters,
  mapActivityLog,
  paginate,
  summarizeActivity,
} from "./activity-logs";
import { activityKeys, fetchActivityLogs } from "./api";
import { ActivityFilters } from "./components/ActivityFilters";
import { ActivityLogsEmptyState } from "./components/ActivityLogsEmptyState";
import { ActivityLogsPagination } from "./components/ActivityLogsPagination";
import { ActivityLogsSkeleton } from "./components/ActivityLogsSkeleton";
import { ActivityLogsTable } from "./components/ActivityLogsTable";
import { ActivitySummaryCards } from "./components/ActivitySummaryCards";
import type { ActivityFilterState } from "./types";

/**
 * Time & Activity Log content for the V2 shell. The shared layout owns the
 * sidebars, navigation and create links; this renders only the page body.
 */
export function ActivityLogsView() {
  const { data, isPending, isError, refetch, isRefetching } = useQuery({
    queryKey: activityKeys.logs,
    queryFn: fetchActivityLogs,
  });
  const [filters, setFilters] = useState<ActivityFilterState>(EMPTY_ACTIVITY_FILTERS);
  const [requestedPage, setRequestedPage] = useState(1);

  const logs = useMemo(() => (data ?? []).map(mapActivityLog), [data]);
  const summary = useMemo(() => summarizeActivity(logs, new Date()), [logs]);
  const options = useMemo(() => getActivityFilterOptions(logs), [logs]);
  const filtered = useMemo(() => filterActivityLogs(logs, filters), [logs, filters]);

  const pageCount = getPageCount(filtered.length, ACTIVITY_PAGE_SIZE);
  const page = clampPage(requestedPage, pageCount);
  const pageLogs = paginate(filtered, page, ACTIVITY_PAGE_SIZE);

  function updateFilter(key: keyof ActivityFilterState, value: string) {
    setFilters((current) => ({ ...current, [key]: value }));
    setRequestedPage(1);
  }

  function clearFilters() {
    setFilters(EMPTY_ACTIVITY_FILTERS);
    setRequestedPage(1);
  }

  return (
    <section className="fb-v2-activity" aria-labelledby="fb-v2-activity-title">
      <h2 id="fb-v2-activity-title" className="fb-v2-activity-title">
        Time &amp; Activity Log
      </h2>

      {isPending ? (
        <ActivityLogsSkeleton />
      ) : isError ? (
        <ActivityLogsEmptyState
          tone="error"
          title="Couldn't load activity logs"
          description="Something went wrong while fetching activity. Please try again."
          actionLabel={isRefetching ? "Retrying…" : "Try again"}
          onAction={() => void refetch()}
        />
      ) : (
        <div className="fb-v2-activity-body">
          <ActivitySummaryCards summary={summary} />
          <ActivityFilters filters={filters} options={options} onChange={updateFilter} />

          {logs.length === 0 ? (
            <ActivityLogsEmptyState
              title="No activity yet"
              description="Team activity will appear here as people create projects, update tasks and log time."
            />
          ) : filtered.length === 0 ? (
            <ActivityLogsEmptyState
              title="No matching activity"
              description="No activity matches the selected filters."
              actionLabel={hasActiveFilters(filters) ? "Clear filters" : undefined}
              onAction={clearFilters}
            />
          ) : (
            <>
              <ActivityLogsTable logs={pageLogs} />
              <ActivityLogsPagination
                page={page}
                pageCount={pageCount}
                pageSize={ACTIVITY_PAGE_SIZE}
                totalItems={filtered.length}
                onPageChange={setRequestedPage}
              />
            </>
          )}
        </div>
      )}
    </section>
  );
}
