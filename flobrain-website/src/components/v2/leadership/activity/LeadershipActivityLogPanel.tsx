"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, ChevronDown } from "lucide-react";
import { useMemo, useState } from "react";
import { ErrorBlock } from "@/components/v2/leadership/dashboard/QueryStates";
import {
  ACTIVITY_TYPE_LABELS,
  fetchActivity,
  fetchInternRows,
  leadershipKeys,
  type ActivityLogApi,
  type ActivityQuery,
  type ActivityTypeApi,
} from "@/lib/api/leadership";
import { fetchProjects, fetchTeams, v2Keys } from "@/lib/v2-api";

const PAGE_SIZE = 7;

type FilterKey = "user" | "activityType" | "project" | "team";
type Filters = Record<FilterKey, string> & { from: string; to: string };
type Option = { value: string; label: string };

const FILTERS: readonly { key: FilterKey; allLabel: string; ariaLabel: string }[] = [
  { key: "user", allLabel: "All Interns", ariaLabel: "Filter by intern" },
  { key: "activityType", allLabel: "All Activities", ariaLabel: "Filter by activity" },
  { key: "project", allLabel: "All Projects", ariaLabel: "Filter by project" },
  { key: "team", allLabel: "All Teams", ariaLabel: "Filter by team" },
];

const EMPTY_FILTERS: Filters = { user: "", activityType: "", project: "", team: "", from: "", to: "" };

const TYPE_OPTIONS: Option[] = Object.entries(ACTIVITY_TYPE_LABELS).map(([value, label]) => ({
  value,
  label,
}));

const DATE_INPUT_CLASS =
  "rounded-[0.25rem] border-0 bg-transparent p-1 text-xs text-[var(--fb-v2-text)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--fb-v2-focus-ring)]";

const dateFormatter = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  timeZone: "UTC",
});

function formatDate(isoDate: string) {
  return dateFormatter.format(new Date(`${isoDate}T00:00:00Z`));
}

function sortOptions(options: Option[]): Option[] {
  return options.sort((a, b) => a.label.localeCompare(b.label));
}

function toQuery(filters: Filters, page: number): ActivityQuery {
  return {
    from: filters.from || undefined,
    to: filters.to || undefined,
    user_id: filters.user || undefined,
    type: (filters.activityType || undefined) as ActivityTypeApi | undefined,
    project_id: filters.project ? Number(filters.project) : undefined,
    team_id: filters.team ? Number(filters.team) : undefined,
    page,
    page_size: PAGE_SIZE,
  };
}

function timeLogged(log: ActivityLogApi): string {
  if (!log.start_clock) return "—";
  return log.end_clock ? `${log.start_clock} - ${log.end_clock}` : log.start_clock;
}

/** Page numbers with "…" gaps, e.g. 1 2 3 4 … 8. */
function pageItems(current: number, total: number): (number | "gap")[] {
  if (total <= 6) return Array.from({ length: total }, (_, i) => i + 1);
  const pages = new Set([1, total, current - 1, current, current + 1]);
  if (current <= 3) [2, 3, 4].forEach((p) => pages.add(p));
  if (current >= total - 2) [total - 3, total - 2, total - 1].forEach((p) => pages.add(p));
  const sorted = [...pages].filter((p) => p >= 1 && p <= total).sort((a, b) => a - b);
  const items: (number | "gap")[] = [];
  sorted.forEach((page, index) => {
    if (index > 0 && page - sorted[index - 1] > 1) items.push("gap");
    items.push(page);
  });
  return items;
}

function ActivityMetric({
  label,
  value,
  description,
}: {
  label: string;
  value: number | string;
  description: string;
}) {
  return (
    <article className="fb-v2-activity-metric">
      <h3>{label}</h3>
      <p className="fb-v2-activity-metric-value">{value}</p>
      <p className="fb-v2-activity-metric-desc">{description}</p>
    </article>
  );
}

/** /leadership/activity: GET /api/activity/ with server-side filters and paging. */
export default function LeadershipActivityLogPanel() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);

  const query = toQuery(filters, page);
  const activity = useQuery({
    queryKey: leadershipKeys.activity(query),
    queryFn: () => fetchActivity(query),
    placeholderData: keepPreviousData,
  });
  const interns = useQuery({ queryKey: leadershipKeys.interns, queryFn: fetchInternRows });
  const teams = useQuery({ queryKey: v2Keys.teams, queryFn: fetchTeams });
  const projects = useQuery({ queryKey: v2Keys.projects, queryFn: fetchProjects });

  const options = useMemo<Record<FilterKey, Option[]>>(() => {
    const people = new Map<string, string>();
    for (const row of interns.data ?? []) people.set(row.id, row.name);
    return {
      user: sortOptions([...people].map(([value, label]) => ({ value, label }))),
      activityType: TYPE_OPTIONS,
      project: sortOptions(
        (projects.data ?? []).map((p) => ({ value: String(p.id), label: p.name }))
      ),
      team: sortOptions((teams.data ?? []).map((t) => ({ value: String(t.id), label: t.name }))),
    };
  }, [interns.data, teams.data, projects.data]);

  const data = activity.data;
  const pageRows = data?.results ?? [];
  const total = data?.pagination.count ?? 0;
  const pageCount = Math.max(1, data?.pagination.total_pages ?? 1);
  const currentPage = Math.min(page, pageCount);
  const firstIndex = (currentPage - 1) * PAGE_SIZE;
  // Short pages keep the table the same height as a full page.
  const fillerRows = PAGE_SIZE - Math.max(pageRows.length, 1);
  const filtered = Object.values(filters).some(Boolean);

  function updateFilter(key: keyof Filters, value: string) {
    setFilters((prev) => ({ ...prev, [key]: value }));
    setPage(1);
  }

  return (
    <div className="fb-v2-dashboard fb-v2-activity">
      <div className="fb-v2-activity-metrics">
        <ActivityMetric
          label="Total Activities"
          value={data ? data.summary.total : "—"}
          description={filtered ? "Matching these filters" : "All time activities"}
        />
        <ActivityMetric
          label="Today's Activities"
          value={data ? String(data.summary.today).padStart(2, "0") : "—"}
          description="Activities today"
        />
        <ActivityMetric
          label="Users Active"
          value={data ? data.summary.active_users : "—"}
          description="Active users today"
        />
      </div>

      <section className="fb-v2-activity-log" aria-label="Activity log">
        <div className="fb-v2-activity-filters">
          {FILTERS.map(({ key, allLabel, ariaLabel }) => (
            <label key={key} className="fb-v2-activity-filter">
              <span className="sr-only">{ariaLabel}</span>
              <select
                value={filters[key]}
                aria-label={ariaLabel}
                onChange={(event) => updateFilter(key, event.target.value)}
              >
                <option value="">{allLabel}</option>
                {options[key].map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
              <ChevronDown size={14} aria-hidden="true" />
            </label>
          ))}
          <label className="fb-v2-activity-filter gap-1 text-xs">
            <span className="text-[var(--fb-v2-text-muted)]">From</span>
            <input
              type="date"
              aria-label="From date"
              className={DATE_INPUT_CLASS}
              value={filters.from}
              max={filters.to || undefined}
              onChange={(event) => updateFilter("from", event.target.value)}
            />
          </label>
          <label className="fb-v2-activity-filter gap-1 text-xs">
            <span className="text-[var(--fb-v2-text-muted)]">To</span>
            <input
              type="date"
              aria-label="To date"
              className={DATE_INPUT_CLASS}
              value={filters.to}
              min={filters.from || undefined}
              onChange={(event) => updateFilter("to", event.target.value)}
            />
          </label>
        </div>

        {activity.isError && (
          <ErrorBlock
            error={activity.error}
            onRetry={() => void activity.refetch()}
            noPermission={{
              title: "No access to activity",
              description: "You can see your own activity and the activity of teams you lead.",
            }}
          />
        )}

        <div className="fb-v2-activity-table-wrap">
          <table className="fb-v2-activity-table">
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">User</th>
                <th scope="col">Role</th>
                <th scope="col">Project</th>
                <th scope="col">Activity Details</th>
                <th scope="col">Time Logged</th>
                <th scope="col">Total</th>
              </tr>
            </thead>
            <tbody>
              {pageRows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="fb-v2-activity-empty">
                    {activity.isPending
                      ? "Loading activities…"
                      : filtered
                        ? "No activities match these filters."
                        : "No activity yet."}
                  </td>
                </tr>
              ) : (
                pageRows.map((log) => (
                  <tr key={log.id}>
                    <td>{formatDate(log.date)}</td>
                    <td className="fb-v2-activity-user">{log.user.name || "—"}</td>
                    <td>{log.role ? `(${log.role})` : "—"}</td>
                    <td>{log.project ? `"${log.project.name}"` : "—"}</td>
                    <td className="fb-v2-activity-details">
                      {log.details || log.activity_label}
                    </td>
                    <td>{timeLogged(log)}</td>
                    <td>{log.minutes !== null ? `${log.minutes} Mins` : "—"}</td>
                  </tr>
                ))
              )}
              {Array.from({ length: fillerRows }, (_, i) => (
                <tr key={`filler-${i}`} className="fb-v2-activity-filler" aria-hidden="true">
                  {Array.from({ length: 7 }, (_, c) => (
                    <td key={c} />
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <nav className="fb-v2-activity-pagination" aria-label="Activity pages">
          <p>
            {pageRows.length === 0
              ? "Showing 0 activities"
              : `Showing ${firstIndex + 1} to ${firstIndex + pageRows.length} of ${total} activities`}
          </p>
          <div className="fb-v2-activity-pages">
            <button
              type="button"
              onClick={() => setPage(currentPage - 1)}
              disabled={currentPage === 1}
            >
              <ArrowLeft size={12} aria-hidden="true" /> Prev
            </button>
            {pageItems(currentPage, pageCount).map((item, index) =>
              item === "gap" ? (
                <span key={`gap-${index}`} aria-hidden="true">
                  …
                </span>
              ) : (
                <button
                  key={item}
                  type="button"
                  aria-label={`Page ${item}`}
                  aria-current={item === currentPage ? "page" : undefined}
                  onClick={() => setPage(item)}
                >
                  {item}
                </button>
              ),
            )}
            <button
              type="button"
              onClick={() => setPage(currentPage + 1)}
              disabled={currentPage === pageCount}
            >
              Next <ArrowRight size={12} aria-hidden="true" />
            </button>
          </div>
        </nav>
      </section>
    </div>
  );
}
