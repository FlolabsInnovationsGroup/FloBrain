/**
 * Intern Dashboard (the member's personal Cockpit), built from the
 * "Intern Dashboard Cockpit", "New Members (empty)" and "Loading" Figma frames
 * (flobrain-dashboard). Mock data until the intern dashboard API exists.
 * Colours come from the --fb-v2-intern-* tokens in globals.css.
 */
import { MessageSquare } from "lucide-react";
import Link from "next/link";

export type InternTaskStatus = "In progress" | "Done" | "Not started";

export type InternDashboardData = {
  kpis: { value: string; label: string; detail?: string }[];
  tasks: {
    title: string;
    project: string;
    deadline: string;
    dueSoon?: string;
    hours: number;
    status: InternTaskStatus;
  }[];
  hours: {
    total: number;
    parts: { label: string; hours: number; tone: "onboarding" | "masterclass" | "project" }[];
  };
  masterclasses: { done: number; assigned: number };
  modules: { done: number; required: number };
  lead?: { name: string; role: string };
  teams: { name: string; project: string; tone: "project" | "masterclass" }[];
  todos: { title: string; time: string }[];
};

export const MOCK_INTERN_DASHBOARD: InternDashboardData = {
  kpis: [
    { value: "87/500", label: "Hours Year to Date" },
    { value: "8", label: "Masterclasses assigned", detail: "3 done · 37%" },
    { value: "7/10", label: "Tasks this week", detail: "Done vs target" },
    { value: "2", label: "Tasks in Progress" },
    { value: "4", label: "Upcoming Deadlines" },
    { value: "4", label: "To-dos" },
    { value: "2", label: "Blockers" },
  ],
  tasks: [
    {
      title: "Weekly report",
      project: "FloBrain Portal",
      deadline: "Sat, Dec 5",
      dueSoon: "In 1 day",
      hours: 2.5,
      status: "In progress",
    },
    {
      title: "Sensor Research v2",
      project: "FloHealth Buddy",
      deadline: "Tue, Dec 8",
      hours: 9,
      status: "In progress",
    },
    {
      title: "Website Audit",
      project: "FloBrain Portal",
      deadline: "Wed, Dec 9",
      hours: 6.5,
      status: "Done",
    },
    {
      title: "Prompt Engineering module",
      project: "Masterclasses",
      deadline: "Thu, Dec 10",
      hours: 0,
      status: "Not started",
    },
    {
      title: "Brand review",
      project: "FloHealth Buddy",
      deadline: "Fri, Dec 11",
      hours: 0,
      status: "Not started",
    },
  ],
  hours: {
    total: 500,
    parts: [
      { label: "Onboarding", hours: 20, tone: "onboarding" },
      { label: "Masterclasses", hours: 18, tone: "masterclass" },
      { label: "Projects", hours: 49, tone: "project" },
    ],
  },
  masterclasses: { done: 3, assigned: 8 },
  modules: { done: 5, required: 8 },
  lead: { name: "Jordan Reyes", role: "Team Lead · Product Design" },
  teams: [
    { name: "Product Design", project: "FloBrain Portal · Primary", tone: "project" },
    { name: "UX Research", project: "FloHealth Buddy", tone: "masterclass" },
  ],
  todos: [
    { title: "Team standup", time: "9:00 AM" },
    { title: "Submit weekly check-in", time: "12:00 PM" },
    { title: "Mentor sync", time: "2:00 PM" },
    { title: "Log today's hours", time: "5:00 PM" },
  ],
};

/** A new member with nothing assigned yet ("New Members (empty)" frame). */
export const EMPTY_INTERN_DASHBOARD: InternDashboardData = {
  kpis: [
    { value: "0/500", label: "Hours Year to Date" },
    { value: "0", label: "Masterclasses assigned" },
    { value: "0", label: "Tasks this week", detail: "No target yet" },
    { value: "0", label: "Tasks in Progress" },
    { value: "0", label: "Upcoming Deadlines" },
    { value: "0", label: "To-dos" },
    { value: "0", label: "Blockers" },
  ],
  tasks: [],
  hours: {
    total: 500,
    parts: [
      { label: "Onboarding", hours: 0, tone: "onboarding" },
      { label: "Masterclasses", hours: 0, tone: "masterclass" },
      { label: "Projects", hours: 0, tone: "project" },
    ],
  },
  masterclasses: { done: 0, assigned: 8 },
  modules: { done: 0, required: 8 },
  teams: [],
  todos: [],
};

const TASK_HEADINGS = ["Task", "Project", "Deadline", "Time Spent", "Status"];

const statusTone: Record<InternTaskStatus, string> = {
  "In progress": "progress",
  Done: "done",
  "Not started": "idle",
};

function percent(done: number, total: number) {
  return total > 0 ? Math.floor((done / total) * 100) : 0;
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase() ?? "")
    .join("");
}

function SectionHead({
  id,
  title,
  link,
}: {
  id: string;
  title: string;
  link?: { href: string; label: string };
}) {
  return (
    <div className="fb-v2-intern-head">
      <h2 id={id} className="fb-v2-intern-title">
        {title}
      </h2>
      {link ? (
        <Link href={link.href} className="fb-v2-intern-link">
          {link.label}
        </Link>
      ) : null}
    </div>
  );
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  return (
    <div
      className="fb-v2-intern-bar"
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
    >
      <span
        className="fb-v2-intern-bar-part"
        data-tone="project"
        style={{ width: `${percent(value, max)}%` }}
      />
    </div>
  );
}

function EmptyBox({ title, children }: { title: string; children: string }) {
  return (
    <div className="fb-v2-intern-empty">
      <p className="fb-v2-intern-empty-title">{title}</p>
      <p>{children}</p>
    </div>
  );
}

function Skeleton({ width }: { width: string }) {
  return <span className="fb-v2-intern-skeleton animate-pulse" style={{ width }} />;
}

function LoadingState() {
  return (
    <div className="fb-v2-intern" aria-busy="true" aria-label="Loading your dashboard">
      <div className="fb-v2-intern-kpis">
        {Array.from({ length: 7 }, (_, i) => (
          <div key={i} className="fb-v2-intern-kpi">
            <Skeleton width="40%" />
            <Skeleton width="70%" />
          </div>
        ))}
      </div>
      <section>
        <SectionHead
          id="intern-tasks-title"
          title="My Tasks and Time"
          link={{ href: "/tasks", label: "View all in Tasks" }}
        />
        <div className="fb-v2-intern-box fb-v2-intern-table-scroll">
          <table className="fb-v2-intern-table">
            <thead>
              <tr>
                {TASK_HEADINGS.map((heading) => (
                  <th key={heading} scope="col">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: 5 }, (_, i) => (
                <tr key={i}>
                  <td>
                    <Skeleton width={i % 2 ? "50%" : "70%"} />
                  </td>
                  <td>
                    <Skeleton width="60%" />
                  </td>
                  <td>
                    <Skeleton width="70%" />
                  </td>
                  <td>
                    <Skeleton width="30%" />
                  </td>
                  <td>
                    <Skeleton width="50%" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <SectionHead id="intern-learning-title" title="Learning Progress" />
        <div className="fb-v2-intern-box fb-v2-intern-learning">
          {Array.from({ length: 3 }, (_, i) => (
            <div key={i} className="fb-v2-intern-learning-row">
              <Skeleton width="10%" />
              <Skeleton width="100%" />
            </div>
          ))}
        </div>
      </section>
      <div className="fb-v2-intern-bottom">
        <section>
          <SectionHead id="intern-team-title" title="My Team" />
          <div className="fb-v2-intern-box fb-v2-intern-card">
            <div className="fb-v2-intern-lead">
              <span className="fb-v2-intern-avatar fb-v2-intern-skeleton animate-pulse" />
              <Skeleton width="35%" />
            </div>
            <Skeleton width="45%" />
            <Skeleton width="35%" />
          </div>
        </section>
        <section>
          <SectionHead
            id="intern-todos-title"
            title="To-dos from My Calendar"
            link={{ href: "/calendar", label: "Open Calendar" }}
          />
          <div className="fb-v2-intern-box fb-v2-intern-card">
            {Array.from({ length: 3 }, (_, i) => (
              <div key={i} className="fb-v2-intern-todo">
                <Skeleton width="45%" />
                <Skeleton width="10%" />
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

export function InternDashboardScreen({
  state = "dashboard",
  data,
}: {
  state?: "dashboard" | "loading" | "empty";
  data?: InternDashboardData;
}) {
  if (state === "loading") return <LoadingState />;

  const d = data ?? (state === "empty" ? EMPTY_INTERN_DASHBOARD : MOCK_INTERN_DASHBOARD);
  const totalHours = d.tasks.reduce((sum, task) => sum + task.hours, 0);
  const hoursDone = d.hours.parts.reduce((sum, part) => sum + part.hours, 0);
  const masterclassPct = percent(d.masterclasses.done, d.masterclasses.assigned);
  const modulePct = percent(d.modules.done, d.modules.required);

  return (
    <div className="fb-v2-intern">
      <div className="fb-v2-intern-kpis">
        {d.kpis.map((kpi) => (
          <article key={kpi.label} className="fb-v2-intern-kpi">
            <p className="fb-v2-intern-kpi-value">{kpi.value}</p>
            <h2 className="fb-v2-intern-kpi-label">{kpi.label}</h2>
            {kpi.detail ? <p className="fb-v2-intern-kpi-label">{kpi.detail}</p> : null}
          </article>
        ))}
      </div>

      <section aria-labelledby="intern-tasks-title">
        <SectionHead
          id="intern-tasks-title"
          title="My Tasks and Time"
          link={{ href: "/tasks", label: "View all in Tasks" }}
        />
        <div className="fb-v2-intern-box fb-v2-intern-table-scroll">
          <table className="fb-v2-intern-table">
            <thead>
              <tr>
                {TASK_HEADINGS.map((heading) => (
                  <th key={heading} scope="col">
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {d.tasks.length === 0 ? (
                <tr>
                  <td colSpan={TASK_HEADINGS.length}>
                    <EmptyBox title="No tasks assigned yet">
                      Tasks from your Team Lead appear here with their deadlines, five at a time.
                    </EmptyBox>
                  </td>
                </tr>
              ) : (
                d.tasks.slice(0, 5).map((task) => (
                  <tr key={task.title}>
                    <td>{task.title}</td>
                    <td>{task.project}</td>
                    <td>
                      {task.deadline}
                      {task.dueSoon ? (
                        <span className="fb-v2-intern-pill">{task.dueSoon}</span>
                      ) : null}
                    </td>
                    <td>{task.hours} h</td>
                    <td>
                      <span className="fb-v2-intern-status" data-tone={statusTone[task.status]}>
                        {task.status}
                      </span>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
            {d.tasks.length > 0 ? (
              <tfoot>
                <tr>
                  <th scope="row" colSpan={3}>
                    Total hours this week:
                  </th>
                  <td>{totalHours} h</td>
                  <td />
                </tr>
              </tfoot>
            ) : null}
          </table>
        </div>
      </section>

      <section aria-labelledby="intern-learning-title">
        <SectionHead id="intern-learning-title" title="Learning Progress" />
        <div className="fb-v2-intern-box fb-v2-intern-learning">
          <div className="fb-v2-intern-learning-row">
            <div className="fb-v2-intern-row-split">
              <strong>Internship Hours</strong>
              <strong>{d.hours.total} Total</strong>
            </div>
            <div
              className="fb-v2-intern-bar"
              role="progressbar"
              aria-label="Internship Hours"
              aria-valuemin={0}
              aria-valuemax={d.hours.total}
              aria-valuenow={hoursDone}
            >
              {d.hours.parts.map((part) => (
                <span
                  key={part.label}
                  className="fb-v2-intern-bar-part"
                  data-tone={part.tone}
                  style={{ width: `${(part.hours / d.hours.total) * 100}%` }}
                />
              ))}
            </div>
            <div className="fb-v2-intern-row-split fb-v2-intern-small">
              <ul className="fb-v2-intern-legend">
                {d.hours.parts.map((part) => (
                  <li key={part.label}>
                    <span
                      className="fb-v2-intern-swatch"
                      data-tone={part.tone}
                      aria-hidden="true"
                    />
                    {part.label} · {part.hours} h
                  </li>
                ))}
              </ul>
              <span className="fb-v2-intern-muted">
                {hoursDone} of {d.hours.total} hours
                {hoursDone > 0 ? ` · ${percent(hoursDone, d.hours.total)}%` : ""}
              </span>
            </div>
          </div>

          <div className="fb-v2-intern-learning-row">
            <div className="fb-v2-intern-row-split">
              <span>
                <strong>Masterclasses</strong>
                <span className="fb-v2-intern-muted">
                  {" "}
                  · {d.masterclasses.done} of {d.masterclasses.assigned} completed, {masterclassPct}
                  %
                </span>
              </span>
              <strong>{d.masterclasses.assigned} Assigned</strong>
            </div>
            <Bar
              label="Masterclasses"
              value={d.masterclasses.done}
              max={d.masterclasses.assigned}
            />
          </div>

          <div className="fb-v2-intern-learning-row">
            <div className="fb-v2-intern-row-split">
              <span>
                <strong>Training Modules</strong>
                <span className="fb-v2-intern-muted">
                  {" "}
                  · {d.modules.done} of {d.modules.required}, {modulePct}%
                </span>
              </span>
              <strong>{d.modules.required} Required</strong>
            </div>
            <Bar label="Training Modules" value={d.modules.done} max={d.modules.required} />
          </div>
        </div>
      </section>

      <div className="fb-v2-intern-bottom">
        <section aria-labelledby="intern-team-title">
          <SectionHead id="intern-team-title" title="My Team" />
          <div className="fb-v2-intern-box fb-v2-intern-card">
            {d.lead ? (
              <>
                <div className="fb-v2-intern-lead">
                  <span className="fb-v2-intern-avatar" aria-hidden="true">
                    {initials(d.lead.name)}
                  </span>
                  <span className="fb-v2-intern-grow fb-v2-intern-stack">
                    <strong>{d.lead.name}</strong>
                    <span className="fb-v2-intern-muted fb-v2-intern-small">{d.lead.role}</span>
                  </span>
                  <Link
                    href="/chats"
                    className="fb-v2-intern-message"
                    aria-label={`Message ${d.lead.name}`}
                  >
                    <MessageSquare size={14} aria-hidden="true" />
                    Message
                  </Link>
                </div>
                <ul className="fb-v2-intern-list">
                  {d.teams.map((team) => (
                    <li key={team.name} className="fb-v2-intern-team">
                      <span
                        className="fb-v2-intern-swatch fb-v2-intern-round"
                        data-tone={team.tone}
                        aria-hidden="true"
                      />
                      <span className="fb-v2-intern-grow">{team.name}</span>
                      <span className="fb-v2-intern-muted">{team.project}</span>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <EmptyBox title="Not on a team yet">
                Leadership assigns teams after onboarding. Your Team Lead and a Message button show
                here then.
              </EmptyBox>
            )}
          </div>
        </section>

        <section aria-labelledby="intern-todos-title">
          <SectionHead
            id="intern-todos-title"
            title="To-dos from My Calendar"
            link={{ href: "/calendar", label: "Open Calendar" }}
          />
          <div className="fb-v2-intern-box fb-v2-intern-card">
            {d.todos.length === 0 ? (
              <EmptyBox title="Nothing on your calendar today">
                Masterclasses and meetings you are invited to show here.
              </EmptyBox>
            ) : (
              <ul className="fb-v2-intern-list">
                {d.todos.map((todo) => (
                  <li key={todo.title}>
                    <label className="fb-v2-intern-todo">
                      <input type="checkbox" className="fb-v2-intern-check" />
                      <span className="fb-v2-intern-grow">{todo.title}</span>
                      <span className="fb-v2-intern-muted">{todo.time}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
