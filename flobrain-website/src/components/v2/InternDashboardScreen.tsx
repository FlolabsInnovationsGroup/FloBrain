"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { formatIsoDate } from "@/lib/v2-api";
import {
  fetchInternDashboard,
  internDashboardKey,
  type InternDashboardApi,
  type InternDashboardTaskApi,
} from "./internDashboardApi";

type TaskStatus = InternDashboardTaskApi["status"];

const STATUS_LABELS: Record<TaskStatus, string> = {
  todo: "To Do",
  in_progress: "In Progress",
  in_review: "In Review",
  blocked: "Blocked",
  done: "Completed",
};

const STATUS_STYLES: Record<TaskStatus, string> = {
  todo: "bg-yellow-500/10 text-yellow-400",
  in_progress: "bg-blue-500/10 text-blue-400",
  in_review: "bg-purple-500/10 text-purple-400",
  blocked: "bg-red-500/10 text-red-400",
  done: "bg-green-500/10 text-green-400",
};

function clampPercent(value: number) {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, Math.round(value)));
}

/** 3725 -> "01:02:05" */
function formatDuration(totalSeconds: number) {
  const s = Math.max(0, Math.floor(totalSeconds || 0));
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
}

/** Hours come back with 2 decimals; one is enough for a KPI. */
function formatHours(hours: number) {
  return String(Math.round((hours || 0) * 10) / 10);
}

function MetricCard({
  label,
  value,
  detail,
}: {
  label: string;
  value: string;
  detail: string;
}) {
  return (
    <div className="rounded-xl border border-white/10 bg-[#17191f] p-5">
      <p className="text-sm text-gray-400">{label}</p>
      <p className="mt-3 text-3xl font-semibold tabular-nums text-white">
        {value}
      </p>
      <p className="mt-2 text-xs text-gray-500">{detail}</p>
    </div>
  );
}

function Section({
  title,
  children,
  action,
}: {
  title: string;
  children: React.ReactNode;
  action?: { label: string; href: string };
}) {
  return (
    <section className="rounded-xl border border-white/10 bg-[#17191f] p-5">
      <div className="mb-5 flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-white">{title}</h2>
        {action && (
          <Link
            href={action.href}
            className="text-sm text-blue-400 hover:underline focus-visible:underline focus-visible:outline-none"
          >
            {action.label}
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}

function StatusLabel({ status }: { status: TaskStatus }) {
  return (
    <span
      className={`whitespace-nowrap rounded-full px-3 py-1 text-xs ${
        STATUS_STYLES[status] ?? STATUS_STYLES.todo
      }`}
    >
      {STATUS_LABELS[status] ?? STATUS_LABELS.todo}
    </span>
  );
}

function EmptyLine({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-gray-400">{children}</p>;
}

function DashboardSkeleton() {
  return (
    <main
      aria-busy="true"
      className="min-h-full w-full space-y-6 bg-[#101116] p-5 text-white md:p-7"
    >
      <span className="sr-only">Loading your dashboard</span>
      <div className="h-8 w-56 animate-pulse rounded bg-white/10" />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <div
            key={index}
            className="h-32 animate-pulse rounded-xl bg-white/10"
          />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-xl bg-white/10" />
      <div className="h-48 animate-pulse rounded-xl bg-white/10" />
    </main>
  );
}

function DashboardHeader() {
  return (
    <header>
      <p className="text-sm text-gray-400">Your personal workspace</p>
      <h1 className="mt-1 text-2xl font-semibold">Intern Dashboard</h1>
      <p className="mt-2 text-sm text-gray-400">
        Keep track of your tasks, learning progress and time.
      </p>
    </header>
  );
}

/**
 * True when the status breakdown adds up to the assigned total. In the
 * backend's legacy fallback (masterclass mirror not configured yet) it reports
 * the team's Notion masterclass count as assigned with every status at 0, so
 * there is nothing per-masterclass to show and /masterclass lists nothing.
 */
function isLearningTracked(learning: InternDashboardApi["learning"]) {
  const breakdown =
    learning.masterclasses_completed +
    learning.masterclasses_in_progress +
    (learning.masterclasses_not_started ?? 0);
  return breakdown === learning.masterclasses_assigned;
}

function LearningProgress({ data }: { data: InternDashboardApi }) {
  const { learning } = data;
  // masterclasses_progress is the backend's average over ALL assigned
  // masterclasses (team-linked ones without a progress row count as 0%), so it
  // can be low even when one masterclass is finished.
  const pct = clampPercent(learning.masterclasses_progress);
  const assigned = learning.masterclasses_assigned;
  const tracked = isLearningTracked(learning);

  if (!tracked) {
    // No link to /masterclass here: that page would show none of these.
    return (
      <Section title="Learning Progress">
        <div className="space-y-4">
          <p className="text-sm text-gray-300">
            <span className="tabular-nums">{assigned}</span>{" "}
            {assigned === 1 ? "masterclass" : "masterclasses"} assigned to your
            team.
          </p>
          <p className="text-xs text-gray-500">
            Progress tracking isn&apos;t available for these yet.
          </p>
          {learning.onboarding_status && (
            <p className="text-xs text-gray-500">
              Onboarding status: {learning.onboarding_status}
            </p>
          )}
        </div>
      </Section>
    );
  }

  return (
    <Section
      title="Learning Progress"
      action={{ label: "Open masterclasses", href: "/masterclass" }}
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between text-sm">
          <span className="text-gray-300">Overall progress</span>
          <span className="tabular-nums text-gray-400">{pct}%</span>
        </div>
        <div
          role="progressbar"
          aria-label="Overall masterclass progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={pct}
          className="h-2 overflow-hidden rounded-full bg-white/10"
        >
          <div
            className="h-full rounded-full bg-blue-500 transition-[width] duration-500 motion-reduce:transition-none"
            style={{ width: `${pct}%` }}
          />
        </div>
        {assigned > 0 ? (
          <p className="text-xs tabular-nums text-gray-500">
            {learning.masterclasses_completed} completed ·{" "}
            {learning.masterclasses_in_progress} in progress ·{" "}
            {learning.masterclasses_not_started ?? 0} not started · {assigned}{" "}
            assigned
          </p>
        ) : (
          <p className="text-xs text-gray-500">
            Your learning progress will update as you complete masterclasses.
          </p>
        )}
        {learning.onboarding_status && (
          <p className="text-xs text-gray-500">
            Onboarding status: {learning.onboarding_status}
          </p>
        )}
      </div>
    </Section>
  );
}

function RefreshErrorBanner({
  onRetry,
  isRetrying,
}: {
  onRetry: () => void;
  isRetrying: boolean;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#17191f] px-5 py-3"
    >
      <p className="text-sm text-gray-300">
        Couldn&apos;t refresh. Showing the last loaded data.
      </p>
      <button
        type="button"
        onClick={onRetry}
        disabled={isRetrying}
        className="rounded-lg border border-white/10 px-3 py-1.5 text-sm text-blue-400 hover:bg-white/5 disabled:opacity-50"
      >
        {isRetrying ? "Retrying…" : "Retry"}
      </button>
    </div>
  );
}

function DashboardContent({
  data,
  refreshError,
}: {
  data: InternDashboardApi;
  /** Shown above the KPIs when a background refetch failed. */
  refreshError?: React.ReactNode;
}) {
  const team = data.teams[0];
  const learningTracked = isLearningTracked(data.learning);

  return (
    <main className="min-h-screen space-y-6 bg-[#101116] p-5 text-white md:p-7">
      <DashboardHeader />

      {refreshError}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Hours Completed"
          value={`${formatHours(data.hours.completed)} / ${data.hours.target}`}
          detail="Your internship hours"
        />
        <MetricCard
          label="Masterclasses Assigned"
          value={String(data.masterclasses_assigned)}
          detail={
            learningTracked
              ? `${data.learning.masterclasses_completed} completed`
              : "Progress not tracked yet"
          }
        />
        <MetricCard
          label="Tasks This Week"
          value={String(data.tasks_this_week.total)}
          detail="Tasks due this week"
        />
        <MetricCard
          label="Tasks In Progress"
          value={String(data.tasks_in_progress.total)}
          detail="Tasks currently being worked on"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Section
            title="My Tasks"
            action={{ label: "View all", href: "/tasks" }}
          >
            {data.my_tasks.length === 0 ? (
              <EmptyLine>No open tasks assigned to you.</EmptyLine>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[550px] text-left text-sm">
                  <thead className="border-b border-white/10 text-xs text-gray-500">
                    <tr>
                      <th className="pb-3 font-medium">Task</th>
                      <th className="pb-3 font-medium">Project</th>
                      <th className="pb-3 font-medium">Due date</th>
                      <th className="pb-3 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.my_tasks.map((task) => (
                      <tr
                        // FloBrain ids are numbers, Notion ids "notion:<uuid>".
                        key={String(task.id)}
                        className="border-b border-white/5 last:border-0"
                      >
                        <td className="py-4 pr-3 text-gray-200">
                          {task.title}
                        </td>
                        <td className="py-4 pr-3 text-gray-400">
                          {task.project ?? task.team ?? "—"}
                        </td>
                        <td className="py-4 pr-3 text-gray-400">
                          {formatIsoDate(task.due_date)}
                        </td>
                        <td className="py-4">
                          <StatusLabel status={task.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          <LearningProgress data={data} />

          <Section title="My Team">
            {team ? (
              <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-xs text-gray-500">Team</dt>
                  <dd className="mt-1 text-gray-200">{team.name}</dd>
                </div>
                <div>
                  <dt className="text-xs text-gray-500">Team lead</dt>
                  <dd className="mt-1 text-gray-200">{team.lead || "—"}</dd>
                </div>
                <div>
                  <dt className="text-xs text-gray-500">Members</dt>
                  <dd className="mt-1 tabular-nums text-gray-200">
                    {team.member_count}
                  </dd>
                </div>
                {data.teams.length > 1 && (
                  <div className="sm:col-span-3">
                    <dt className="text-xs text-gray-500">Also in</dt>
                    <dd className="mt-1 text-gray-400">
                      {data.teams
                        .slice(1)
                        .map((t) => t.name)
                        .join(", ")}
                    </dd>
                  </div>
                )}
              </dl>
            ) : (
              <div className="py-5 text-center">
                <p className="text-sm text-gray-400">
                  Your team information will appear here when you are assigned
                  to a team.
                </p>
              </div>
            )}
          </Section>
        </div>

        <div className="space-y-6">
          <Section
            title="Upcoming Deadlines"
            action={{ label: "View all", href: "/tasks" }}
          >
            {data.deadlines.length === 0 ? (
              <EmptyLine>No deadlines in the next two weeks.</EmptyLine>
            ) : (
              <ul className="space-y-4">
                {data.deadlines.map((deadline, index) => (
                  <li
                    // Titles are not unique (a task and a project can share
                    // one), so the index keeps keys stable for this render.
                    key={`${deadline.kind}-${deadline.title}-${index}`}
                    className="flex items-center justify-between gap-3"
                  >
                    <p className="text-sm text-gray-300">{deadline.title}</p>
                    <span
                      className={`shrink-0 text-xs ${
                        deadline.overdue ? "text-red-400" : "text-gray-500"
                      }`}
                    >
                      {deadline.overdue && "Overdue · "}
                      {formatIsoDate(deadline.date)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section
            title="To-Dos"
            action={{ label: "Manage", href: "/calendar" }}
          >
            {data.todos.length === 0 ? (
              <EmptyLine>No open to-dos.</EmptyLine>
            ) : (
              // Read-only here: ticking a to-do needs PATCH /api/calendar/todos/
              // and lives on the Calendar page, so the boxes are disabled.
              <ul className="space-y-4">
                {data.todos.map((todo) => (
                  <li
                    key={todo.id}
                    className="flex items-start gap-3 text-sm text-gray-300"
                  >
                    <input
                      type="checkbox"
                      checked={todo.completed}
                      disabled
                      readOnly
                      aria-label={todo.title}
                      className="mt-0.5 accent-blue-500"
                    />
                    <span>{todo.title}</span>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Blockers">
            {data.blockers.length === 0 ? (
              <EmptyLine>No blockers to display.</EmptyLine>
            ) : (
              <ul className="space-y-3">
                {data.blockers.map((task) => (
                  <li key={String(task.id)} className="text-sm text-gray-300">
                    {task.title}
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Calendar To-Dos">
            <p className="text-sm text-gray-400">
              Your upcoming calendar items will appear here.
            </p>
          </Section>

          <Section title="My Time">
            <p className="text-2xl font-semibold tabular-nums text-white">
              {formatDuration(data.my_time.today_seconds)}
            </p>
            <p className="mt-2 text-xs text-gray-500">
              {data.my_time.running
                ? `Timer running${
                    data.my_time.running.task
                      ? ` on ${data.my_time.running.task}`
                      : ""
                  }`
                : "Time tracked today"}
            </p>
          </Section>
        </div>
      </div>
    </main>
  );
}

export function InternDashboardScreen({
  state = "dashboard",
}: {
  /**
   * Optional override for previews/stories. "dashboard" (default) loads the
   * signed-in user's data from GET /api/me/intern-dashboard/.
   */
  state?: "dashboard" | "loading" | "empty";
}) {
  const query = useQuery({
    queryKey: internDashboardKey,
    queryFn: fetchInternDashboard,
    // Previews that force a state must not hit the API.
    enabled: state === "dashboard",
  });

  if (state === "loading") {
    return <DashboardSkeleton />;
  }

  if (state === "empty") {
    return (
      <main className="flex min-h-[65vh] items-center justify-center p-6">
        <div className="max-w-md text-center">
          <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-white/5 text-3xl">
            ✨
          </div>
          <h1 className="text-2xl font-semibold text-white">
            Welcome to your dashboard!
          </h1>
          <p className="mt-3 text-sm leading-6 text-gray-400">
            Your tasks and team details will appear here once they are assigned.
            Check back soon.
          </p>
        </div>
      </main>
    );
  }

  if (query.isPending) {
    return <DashboardSkeleton />;
  }

  const data = query.data;

  if (!data) {
    // Not pending and no data means the first load failed. 401s are handled by
    // the apiClient refresh/redirect interceptor, so this is a network or
    // server failure. A failed *background* refetch keeps the cached data and
    // falls through to the banner below instead.
    return (
      <main className="min-h-screen space-y-6 bg-[#101116] p-5 text-white md:p-7">
        <DashboardHeader />
        <div
          role="alert"
          className="rounded-xl border border-white/10 bg-[#17191f] p-5"
        >
          <p className="text-sm text-gray-200">
            Couldn&apos;t load your dashboard.
          </p>
          <p className="mt-1 text-xs text-gray-500">
            Check your connection and try again.
          </p>
          <button
            type="button"
            onClick={() => void query.refetch()}
            disabled={query.isFetching}
            className="mt-4 rounded-lg border border-white/10 px-4 py-2 text-sm text-blue-400 hover:bg-white/5 disabled:opacity-50"
          >
            {query.isFetching ? "Retrying…" : "Retry"}
          </button>
        </div>
      </main>
    );
  }

  return (
    <DashboardContent
      data={data}
      refreshError={
        query.isError ? (
          <RefreshErrorBanner
            onRetry={() => void query.refetch()}
            isRetrying={query.isFetching}
          />
        ) : undefined
      }
    />
  );
}
