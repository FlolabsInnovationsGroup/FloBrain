import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Calendar,
  CheckSquare,
  ChevronRight,
  Clock,
  FileText,
  MessageSquare,
  Users,
} from "lucide-react";
import type { ReactNode } from "react";
import {
  type CockpitData,
  type CockpitState,
  currentTasks,
  deadlineChip,
  formatStartDate,
  hoursSummary,
  initials,
  taskStatusLabel,
  weekRange,
} from "./cockpitData";

type CardProps = { state: CockpitState; data: CockpitData; now?: Date };

function CardHead({
  id,
  title,
  subtitle,
  action,
}: {
  id: string;
  title: string;
  subtitle?: string;
  action?: { href: string; label: string };
}) {
  return (
    <div className="fb-v2-cockpit-card-head">
      <div>
        <h3 id={id} className="fb-v2-cockpit-card-title">
          {title}
        </h3>
        {subtitle ? <p className="fb-v2-cockpit-card-sub">{subtitle}</p> : null}
      </div>
      {action ? (
        <Link href={action.href} className="fb-v2-cockpit-action">
          {action.label}
          <ArrowRight size={14} strokeWidth={1.75} aria-hidden="true" />
        </Link>
      ) : null}
    </div>
  );
}

function Skeleton({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="fb-v2-cockpit-skeleton" role="status" aria-label={label}>
      {children}
    </div>
  );
}

function Bone({ className }: { className: string }) {
  return <span className={`fb-v2-cockpit-bone animate-pulse ${className}`} />;
}

function EmptyBlock({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <div className="fb-v2-cockpit-empty">
      <span className="fb-v2-cockpit-empty-icon">{icon}</span>
      <p className="fb-v2-cockpit-empty-title">{title}</p>
      <p className="fb-v2-cockpit-empty-text">{text}</p>
    </div>
  );
}

export function HoursCard({ state, data }: CardProps) {
  const { total, parts } = hoursSummary(data.hours);
  const empty = total === 0;
  return (
    <section className="fb-v2-cockpit-card" aria-labelledby="fb-v2-cockpit-hours">
      <CardHead
        id="fb-v2-cockpit-hours"
        title="Internship hours"
        subtitle={
          empty
            ? "Starts counting when you log your first hours"
            : `Since you started on ${formatStartDate(data.startedOn)}`
        }
        action={{ href: "/time", label: "Open Time" }}
      />
      {state === "loading" ? (
        <Skeleton label="Loading internship hours">
          <Bone className="fb-v2-cockpit-bone-number" />
          <Bone className="fb-v2-cockpit-bone-bar" />
          <span className="fb-v2-cockpit-bone-row">
            <Bone className="fb-v2-cockpit-bone-legend" />
            <Bone className="fb-v2-cockpit-bone-legend" />
            <Bone className="fb-v2-cockpit-bone-legend" />
          </span>
        </Skeleton>
      ) : (
        <>
          <p className="fb-v2-cockpit-stat">
            <span className="fb-v2-cockpit-number">{total} h</span>
            <span className="fb-v2-cockpit-stat-note">
              {empty
                ? "Nothing logged yet. Onboarding is usually first."
                : `total logged · ${data.hoursThisWeek} h this week`}
            </span>
          </p>
          <div
            className="fb-v2-cockpit-hours-bar"
            role="img"
            aria-label={
              empty
                ? "No hours logged yet"
                : parts.map((part) => `${part.label} ${part.hours} hours`).join(", ")
            }
          >
            {parts.map((part) => (
              <span
                key={part.key}
                className={`fb-v2-cockpit-seg-${part.key}`}
                style={{ width: `${part.percent}%` }}
              />
            ))}
          </div>
          <ul className="fb-v2-cockpit-legend">
            {parts.map((part) => (
              <li key={part.key}>
                <span className={`fb-v2-cockpit-swatch fb-v2-cockpit-seg-${part.key}`} />
                <span>
                  <span className="fb-v2-cockpit-legend-name">{part.label}</span>
                  <span className="fb-v2-cockpit-legend-value">
                    {empty ? "0 h" : `${part.hours} h · ${part.percent}%`}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

export function WeeklyTasksCard({ state, data, now }: CardProps) {
  const { completed, target, lastWeek } = data.weekly;
  const remaining = target === null ? 0 : Math.max(0, target - completed);
  return (
    <section className="fb-v2-cockpit-card" aria-labelledby="fb-v2-cockpit-weekly">
      <CardHead
        id="fb-v2-cockpit-weekly"
        title="Tasks this week"
        subtitle={weekRange(now)}
        action={{ href: "/tasks", label: "Open Tasks" }}
      />
      {state === "loading" ? (
        <Skeleton label="Loading weekly tasks">
          <Bone className="fb-v2-cockpit-bone-number" />
          <Bone className="fb-v2-cockpit-bone-bar" />
          <Bone className="fb-v2-cockpit-bone-line" />
        </Skeleton>
      ) : target === null ? (
        <>
          <p className="fb-v2-cockpit-stat">
            <span className="fb-v2-cockpit-number">{completed}</span>
            <span className="fb-v2-cockpit-stat-note fb-v2-cockpit-stat-note-lg">
              completed · no target yet
            </span>
          </p>
          <div className="fb-v2-cockpit-target-empty" aria-hidden="true" />
          <div className="fb-v2-cockpit-foot">
            <p className="fb-v2-cockpit-foot-title">No weekly target yet</p>
            <p className="fb-v2-cockpit-card-sub">
              Your Team Lead sets one when you join a project.
            </p>
          </div>
        </>
      ) : (
        <>
          <p className="fb-v2-cockpit-stat">
            <span className="fb-v2-cockpit-number">{completed}</span>
            <span className="fb-v2-cockpit-stat-note fb-v2-cockpit-stat-note-lg">
              of {target} completed
            </span>
          </p>
          <div
            className="fb-v2-cockpit-target"
            role="img"
            aria-label={`${completed} of ${target} weekly tasks completed`}
            style={{ gridTemplateColumns: `repeat(${target}, minmax(0, 1fr))` }}
          >
            {Array.from({ length: target }, (_, index) => (
              <span key={index} data-done={index < completed} />
            ))}
          </div>
          <div className="fb-v2-cockpit-foot">
            <p className="fb-v2-cockpit-foot-title">
              {remaining > 0
                ? `${remaining} more to reach your target`
                : "You reached your target this week"}
            </p>
            <p className="fb-v2-cockpit-card-sub">
              Set by your Team Lead
              {lastWeek !== null ? ` · Last week ${lastWeek} of ${target}` : ""}
            </p>
          </div>
        </>
      )}
    </section>
  );
}

export function CurrentTasksCard({ state, data, now }: CardProps) {
  const { shown, open } = currentTasks(data.tasks);
  return (
    <section className="fb-v2-cockpit-card" aria-labelledby="fb-v2-cockpit-tasks">
      <CardHead
        id="fb-v2-cockpit-tasks"
        title="Current tasks"
        subtitle={
          state === "loading"
            ? "Loading…"
            : open === 0
              ? "Nothing assigned yet"
              : `${shown.length} of ${open} open, soonest deadline first`
        }
        action={{ href: "/tasks", label: "View all in Tasks" }}
      />
      {state === "loading" ? (
        <Skeleton label="Loading current tasks">
          {[0, 1, 2, 3, 4].map((row) => (
            <span key={row} className="fb-v2-cockpit-task-skeleton">
              <span className="fb-v2-cockpit-bone-stack">
                <Bone className="fb-v2-cockpit-bone-title" />
                <Bone className="fb-v2-cockpit-bone-meta" />
              </span>
              <Bone className="fb-v2-cockpit-bone-chip" />
            </span>
          ))}
        </Skeleton>
      ) : shown.length === 0 ? (
        <EmptyBlock
          icon={<CheckSquare size={20} strokeWidth={1.75} aria-hidden="true" />}
          title="No open tasks"
          text="When your Team Lead assigns you a task, it shows here with its deadline. Up to five, soonest first."
        />
      ) : (
        <ul className="fb-v2-cockpit-tasks">
          {shown.map((task) => {
            const chip = deadlineChip(task, now);
            return (
              <li key={task.id}>
                <Link href="/tasks" className="fb-v2-cockpit-task">
                  <span className="fb-v2-cockpit-task-text">
                    <span className="fb-v2-cockpit-task-title">{task.title}</span>
                    <span className="fb-v2-cockpit-card-sub">
                      {task.project} · {taskStatusLabel(task.status)}
                    </span>
                  </span>
                  <span className="fb-v2-cockpit-chip" data-kind={chip.kind}>
                    {chip.kind === "overdue" ? (
                      <AlertCircle size={12} strokeWidth={2} aria-hidden="true" />
                    ) : null}
                    {chip.kind === "today" ? (
                      <Clock size={12} strokeWidth={2} aria-hidden="true" />
                    ) : null}
                    {chip.label}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

export function TeamCard({ state, data }: CardProps) {
  const primaryRoom = data.teams.find((team) => team.primary)?.roomId;
  return (
    <section className="fb-v2-cockpit-card" aria-labelledby="fb-v2-cockpit-team">
      <CardHead id="fb-v2-cockpit-team" title="Your team" />
      {state === "loading" ? (
        <Skeleton label="Loading your team">
          <span className="fb-v2-cockpit-lead">
            <Bone className="fb-v2-cockpit-bone-avatar" />
            <span className="fb-v2-cockpit-bone-stack">
              <Bone className="fb-v2-cockpit-bone-title" />
              <Bone className="fb-v2-cockpit-bone-meta" />
            </span>
          </span>
          <Bone className="fb-v2-cockpit-bone-button" />
          <Bone className="fb-v2-cockpit-bone-line" />
          <Bone className="fb-v2-cockpit-bone-line" />
        </Skeleton>
      ) : !data.lead ? (
        <EmptyBlock
          icon={<Users size={20} strokeWidth={1.75} aria-hidden="true" />}
          title="Not on a team yet"
          text="Leadership assigns teams after onboarding. Your Team Lead and a message shortcut appear here then."
        />
      ) : (
        <>
          <div className="fb-v2-cockpit-team-block">
            <p className="fb-v2-cockpit-label">Team Lead</p>
            <div className="fb-v2-cockpit-lead">
              <span className="fb-v2-cockpit-avatar" aria-hidden="true">
                {initials(data.lead.name)}
              </span>
              <span>
                <span className="fb-v2-cockpit-lead-name">{data.lead.name}</span>
                <span className="fb-v2-cockpit-card-sub">{data.lead.role}</span>
              </span>
            </div>
            <Link
              href={primaryRoom ? `/chats/rooms/${primaryRoom}` : "/chats/rooms"}
              className="fb-v2-cockpit-primary"
            >
              <MessageSquare size={16} strokeWidth={1.75} aria-hidden="true" />
              Message {data.lead.name.split(" ")[0]}
            </Link>
          </div>
          <hr className="fb-v2-cockpit-rule" />
          <div>
            <p className="fb-v2-cockpit-label">Assigned teams · {data.teams.length}</p>
            <ul className="fb-v2-cockpit-teams">
              {data.teams.map((team) => (
                <li key={team.id}>
                  <Link
                    href={team.roomId ? `/chats/rooms/${team.roomId}` : "/chats/rooms"}
                    className="fb-v2-cockpit-team-row"
                  >
                    <span className="fb-v2-cockpit-task-text">
                      <span className="fb-v2-cockpit-task-title">{team.name}</span>
                      <span className="fb-v2-cockpit-card-sub">
                        {team.project} · {team.members} members{team.primary ? " · Primary" : ""}
                      </span>
                    </span>
                    <ChevronRight size={16} strokeWidth={1.75} aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </>
      )}
    </section>
  );
}

const MODULES = [
  { label: "Tasks", hint: "All your tasks", href: "/tasks", icon: CheckSquare },
  { label: "Time", hint: "Log your hours", href: "/time", icon: Clock },
  { label: "Calendar", hint: "Masterclasses", href: "/calendar", icon: Calendar },
  { label: "Docs", hint: "Guides and docs", href: "/docs", icon: FileText },
  { label: "Chats", hint: "AI and messages", href: "/chats", icon: MessageSquare },
] as const;

export function ModuleLinks() {
  return (
    <nav className="fb-v2-cockpit-modules" aria-label="Go to a module">
      {MODULES.map(({ label, hint, href, icon: Icon }) => (
        <Link key={href} href={href} className="fb-v2-cockpit-module">
          <span className="fb-v2-cockpit-module-icon">
            <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
          </span>
          <span className="fb-v2-cockpit-task-text">
            <span className="fb-v2-cockpit-module-title">{label}</span>
            <span className="fb-v2-cockpit-card-sub">{hint}</span>
          </span>
        </Link>
      ))}
    </nav>
  );
}
