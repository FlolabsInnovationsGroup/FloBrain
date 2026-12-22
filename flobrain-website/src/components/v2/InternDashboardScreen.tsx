"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiErrorMessage } from "@/lib/api/common";
import {
  fetchInternDashboard,
  leadershipKeys,
  type DashboardTaskApi,
  type InternDashboardApi,
  type SourcedCount,
} from "@/lib/api/leadership";
import { updateTodo } from "@/lib/api/calendar";
import { formatIsoDate } from "@/lib/v2-api";
import { cn } from "@/lib/utils";

const CARD_CLASS = "rounded-xl border border-[var(--fb-v2-border)] bg-[var(--fb-v2-metric-bg)] p-5";

function MetricCard({
  label,
  value,
  detail,
  hint,
}: {
  label: string;
  value: string;
  detail: string;
  hint?: string;
}) {
  return (
    <article className={CARD_CLASS}>
      <h2 className="text-sm font-normal text-[var(--fb-v2-text-muted)]">{label}</h2>
      <p className="mt-3 text-3xl font-semibold tabular-nums text-[var(--fb-v2-heading)]">{value}</p>
      <p className="mt-2 text-xs text-[var(--fb-v2-text-subtle)]">{detail}</p>
      {hint ? <p className="mt-1 text-[0.6875rem] text-[var(--fb-v2-text-subtle)]">{hint}</p> : null}
    </article>
  );
}

function Section({
  title,
  children,
  action,
}: {
  title: string;
  children: ReactNode;
  action?: { label: string; href: string };
}) {
  return (
    <section className={CARD_CLASS} aria-label={title}>
      <div className="mb-5 flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-[var(--fb-v2-heading)]">{title}</h2>
        {action && (
          <Link href={action.href} className="text-sm text-[var(--fb-v2-accent)] hover:underline">
            {action.label}
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}

function Muted({ children }: { children: ReactNode }) {
  return <p className="text-sm text-[var(--fb-v2-text-muted)]">{children}</p>;
}

const STATUS_LABEL: Record<string, { label: string; className: string }> = {
  todo: { label: "To Do", className: "bg-[var(--fb-v2-warning-subtle)] text-[var(--fb-v2-warning)]" },
  in_progress: {
    label: "In Progress",
    className: "bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-v2-accent)]",
  },
  in_review: {
    label: "In Review",
    className: "bg-[var(--fb-v2-accent-subtle)] text-[var(--fb-v2-accent)]",
  },
  blocked: { label: "Blocked", className: "bg-[var(--fb-v2-error-subtle)] text-[var(--fb-v2-error)]" },
  done: { label: "Completed", className: "bg-[var(--fb-v2-success-subtle)] text-[var(--fb-v2-success)]" },
};

function StatusLabel({ task }: { task: DashboardTaskApi }) {
  const status = STATUS_LABEL[task.blocked ? "blocked" : task.status] ?? STATUS_LABEL.todo;
  return <span className={cn("rounded-full px-3 py-1 text-xs", status.className)}>{status.label}</span>;
}

function SourceTag({ source }: { source: "flobrain" | "notion" }) {
  if (source !== "notion") return null;
  return <span className="ml-2 text-[0.6875rem] text-[var(--fb-v2-text-subtle)]">Notion</span>;
}

function sourcesHint(count: SourcedCount, notionEnabled: boolean): string | undefined {
  return notionEnabled ? `FloBrain ${count.sources.flobrain} · Notion ${count.sources.notion}` : undefined;
}

function formatHours(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

function formatDuration(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
}

function LoadingState() {
  return (
    <div className="w-full space-y-6 p-5 md:p-7" role="status" aria-label="Loading your dashboard">
      <div className="h-8 w-56 animate-pulse rounded bg-[var(--fb-v2-surface-raised)]" />
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 4 }).map((_, index) => (
          <div key={index} className="h-32 animate-pulse rounded-xl bg-[var(--fb-v2-surface-raised)]" />
        ))}
      </div>
      <div className="h-64 animate-pulse rounded-xl bg-[var(--fb-v2-surface-raised)]" />
    </div>
  );
}

function TodoList({ todos }: { todos: InternDashboardApi["todos"] }) {
  const queryClient = useQueryClient();
  const toggle = useMutation({
    mutationFn: ({ id, completed }: { id: number; completed: boolean }) => updateTodo(id, { completed }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: leadershipKeys.internDashboard }),
  });

  if (todos.length === 0) return <Muted>No open to-dos.</Muted>;

  return (
    <div className="space-y-4">
      {todos.map((todo) => (
        <label key={todo.id} className="flex items-start gap-3 text-sm text-[var(--fb-v2-text)]">
          <input
            type="checkbox"
            className="mt-0.5 accent-[var(--fb-v2-accent)]"
            checked={todo.completed}
            disabled={toggle.isPending}
            onChange={(event) => toggle.mutate({ id: todo.id, completed: event.target.checked })}
          />
          <span>{todo.title}</span>
        </label>
      ))}
      {toggle.isError && (
        <p role="alert" className="text-xs text-[var(--fb-v2-error)]">
          {apiErrorMessage(toggle.error)}
        </p>
      )}
    </div>
  );
}

/** /intern-dashboard: everything comes from GET /api/me/intern-dashboard/. */
export function InternDashboardScreen() {
  const { data, isPending, isError, error, refetch } = useQuery({
    queryKey: leadershipKeys.internDashboard,
    queryFn: fetchInternDashboard,
  });

  if (isPending) return <LoadingState />;

  if (isError || !data) {
    return (
      <div className="flex min-h-[50vh] flex-col items-center justify-center gap-3 p-6 text-center" role="alert">
        <p className="text-sm text-[var(--fb-v2-error)]">{apiErrorMessage(error)}</p>
        <button type="button" className="fb-v2-btn-ghost" onClick={() => void refetch()}>
          Try again
        </button>
      </div>
    );
  }

  const notion = data.notion.enabled;
  const { hours, learning } = data;
  const isNew = data.teams.length === 0 && data.my_tasks.length === 0;

  return (
    <div className="w-full space-y-6 p-5 text-[var(--fb-v2-text)] md:p-7">
      <header>
        <p className="text-sm text-[var(--fb-v2-text-muted)]">Your personal workspace</p>
        <h1 className="mt-1 text-2xl font-semibold text-[var(--fb-v2-heading)]">Intern Dashboard</h1>
        <p className="mt-2 text-sm text-[var(--fb-v2-text-muted)]">
          {isNew
            ? "Welcome! Your tasks and team details will appear here once they are assigned."
            : "Keep track of your tasks, learning progress and time."}
        </p>
      </header>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Hours Completed"
          value={`${formatHours(hours.completed)} / ${hours.target}`}
          detail={`Your internship hours (${hours.percent}%)`}
          hint={
            notion
              ? `FloBrain ${formatHours(hours.sources.flobrain)}h · Notion ${formatHours(hours.sources.notion)}h`
              : undefined
          }
        />
        <MetricCard
          label="Masterclasses Assigned"
          value={String(data.masterclasses_assigned)}
          detail="Your learning assignments"
        />
        <MetricCard
          label="Tasks This Week"
          value={String(data.tasks_this_week.total)}
          detail="Tasks due this week"
          hint={sourcesHint(data.tasks_this_week, notion)}
        />
        <MetricCard
          label="Tasks In Progress"
          value={String(data.tasks_in_progress.total)}
          detail="Tasks currently being worked on"
          hint={sourcesHint(data.tasks_in_progress, notion)}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Section title="My Tasks" action={{ label: "View all", href: "/tasks" }}>
            {data.my_tasks.length === 0 ? (
              <Muted>No open tasks assigned to you.</Muted>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[550px] text-left text-sm">
                  <thead className="border-b border-[var(--fb-v2-border)] text-xs text-[var(--fb-v2-text-subtle)]">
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
                        key={`${task.source}-${task.id}`}
                        className="border-b border-[var(--fb-v2-divider)] last:border-0"
                      >
                        <td className="py-4 pr-3 text-[var(--fb-v2-text)]">
                          {task.title}
                          <SourceTag source={task.source} />
                        </td>
                        <td className="py-4 pr-3 text-[var(--fb-v2-text-muted)]">
                          {task.project ?? task.team ?? "—"}
                        </td>
                        <td className="py-4 pr-3 text-[var(--fb-v2-text-muted)]">
                          {task.due_date ? formatIsoDate(task.due_date) : "—"}
                        </td>
                        <td className="py-4">
                          <StatusLabel task={task} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          <Section title="Learning Progress">
            <div className="space-y-4">
              <div className="flex items-center justify-between text-sm">
                <span className="text-[var(--fb-v2-text)]">Overall progress</span>
                <span className="text-[var(--fb-v2-text-muted)]">{learning.masterclasses_progress}%</span>
              </div>
              <div
                className="h-2 overflow-hidden rounded-full bg-[var(--fb-v2-progress-track)]"
                role="progressbar"
                aria-label="Learning progress"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={learning.masterclasses_progress}
              >
                <div
                  className="h-full rounded-full bg-[var(--fb-v2-accent)]"
                  style={{ width: `${Math.min(100, Math.max(0, learning.masterclasses_progress))}%` }}
                />
              </div>
              <p className="text-xs text-[var(--fb-v2-text-subtle)]">
                {learning.masterclasses_assigned === 0
                  ? "Your learning progress will update as you complete masterclasses."
                  : `${learning.masterclasses_completed} completed · ${learning.masterclasses_in_progress} in progress · ${learning.masterclasses_assigned} assigned`}
              </p>
              {learning.onboarding_status ? (
                <p className="text-xs text-[var(--fb-v2-text-subtle)]">
                  Onboarding: {learning.onboarding_status}
                </p>
              ) : null}
            </div>
          </Section>

          <Section title="My Team">
            {data.teams.length === 0 ? (
              <div className="py-5 text-center">
                <Muted>Your team information will appear here when you are assigned to a team.</Muted>
              </div>
            ) : (
              <ul className="space-y-3">
                {data.teams.map((team) => (
                  <li key={team.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span className="font-medium text-[var(--fb-v2-heading)]">{team.name}</span>
                    <span className="text-xs text-[var(--fb-v2-text-muted)]">
                      Lead: {team.lead || "—"} · {team.member_count} members · You: {team.my_role}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>

        <div className="space-y-6">
          <Section title="Upcoming Deadlines" action={{ label: "View all", href: "/calendar" }}>
            {data.deadlines.length === 0 ? (
              <Muted>No deadlines in the next two weeks.</Muted>
            ) : (
              <div className="space-y-4">
                {data.deadlines.map((deadline, index) => (
                  <div
                    key={`${deadline.kind}-${deadline.title}-${index}`}
                    className="flex items-center justify-between gap-3"
                  >
                    <p className="text-sm text-[var(--fb-v2-text)]">
                      {deadline.title}
                      <SourceTag source={deadline.source} />
                    </p>
                    <span
                      className={cn(
                        "shrink-0 text-xs",
                        deadline.overdue ? "text-[var(--fb-v2-error)]" : "text-[var(--fb-v2-text-subtle)]"
                      )}
                    >
                      {deadline.overdue ? "Overdue · " : ""}
                      {formatIsoDate(deadline.date)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Section>

          <Section title="To-Dos">
            <TodoList todos={data.todos} />
          </Section>

          <Section title="Blockers">
            {data.blockers.length === 0 ? (
              <Muted>No blockers to display.</Muted>
            ) : (
              <ul className="space-y-3">
                {data.blockers.map((task) => (
                  <li key={`${task.source}-${task.id}`} className="text-sm text-[var(--fb-v2-text)]">
                    {task.title}
                    <SourceTag source={task.source} />
                    {task.project ? (
                      <span className="block text-xs text-[var(--fb-v2-text-muted)]">{task.project}</span>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="My Time" action={{ label: "Open timer", href: "/time" }}>
            <p className="text-2xl font-semibold tabular-nums text-[var(--fb-v2-heading)]">
              {formatDuration(data.my_time.today_seconds)}
            </p>
            <p className="mt-2 text-xs text-[var(--fb-v2-text-subtle)]">
              {data.my_time.running
                ? `Timer running${data.my_time.running.task ? ` on "${data.my_time.running.task}"` : ""}`
                : "Time tracked today"}
            </p>
          </Section>
        </div>
      </div>
    </div>
  );
}
