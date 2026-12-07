/**
 * Intern Dashboard (Personal Tasks), built from the "Intern Dashboard" Figma frame
 * (flobrain-dashboard). Mock data until the intern dashboard API exists.
 * Colours come from the --fb-v2-intern-* tokens in globals.css.
 */

type TaskStatus = "On Track" | "Done" | "At Risk";

type DashboardTask = {
  title: string;
  project: string;
  hours: number;
  status: TaskStatus;
};

type LearningRow = {
  label: string;
  /** Right-hand total, e.g. "8 Assigned". */
  total: string;
  /** Text under the fill end, e.g. "37% Completed". */
  caption: string;
  /** Text under the right end, e.g. "3 of 8 completed". */
  done: string;
  percent: number;
  /** Number of segments the tick marks split the bar into. */
  segments: number;
};

type Deadline = {
  title: string;
  date: string;
  dueIn: string;
  urgent?: boolean;
};

type CalendarTodo = { title: string; time: string };

const kpis = [
  { value: "87/500", label: "Hours Year to Date" },
  { value: "3", label: "Masterclass'" },
  { value: "5", label: "Tasks in Progress" },
  { value: "4", label: "Upcoming Deadlines" },
  { value: "4", label: "To-dos" },
  { value: "2", label: "Blockers" },
];

const tasks: DashboardTask[] = [
  { title: "Website Audit", project: "FloBrain Portal", hours: 6.5, status: "On Track" },
  { title: "Sensor Research v2", project: "FloHealth Buddy", hours: 9, status: "On Track" },
  { title: "Onboarding docs", project: "Onboarding", hours: 3, status: "Done" },
  { title: "Weekly report", project: "FloBrain Portal", hours: 2.5, status: "At Risk" },
  { title: "Brand review", project: "FloHealth Buddy", hours: 1, status: "On Track" },
];

const learning: LearningRow[] = [
  {
    label: "Masterclass'",
    total: "8 Assigned",
    caption: "37% Completed",
    done: "3 of 8 completed",
    percent: 37,
    segments: 8,
  },
  {
    label: "Internship Hours",
    total: "500 Total",
    caption: "17% Completion",
    done: "87 Completed Hours",
    percent: 17,
    segments: 10,
  },
  {
    label: "Training Modules",
    total: "8 Required",
    caption: "63% Completion",
    done: "5 of 8",
    percent: 63,
    segments: 8,
  },
];

const deadlines: Deadline[] = [
  { title: "Weekly report", date: "Fri, Nov 29", dueIn: "In 1 day", urgent: true },
  { title: "Sensor Research v2", date: "Mon, Dec 2", dueIn: "In 4 days" },
  { title: "Website Audit", date: "Wed, Dec 4", dueIn: "In 6 days" },
  { title: "Prompt Engineering module", date: "Fri, Dec 6", dueIn: "In 8 days" },
];

const todos: CalendarTodo[] = [
  { title: "Team standup", time: "9:00 AM" },
  { title: "Submit weekly check-in", time: "12:00 PM" },
  { title: "Mentor sync", time: "2:00 PM" },
  { title: "Log today's hours", time: "5:00 PM" },
];

const statusTone: Record<TaskStatus, "success" | "warning"> = {
  "On Track": "success",
  Done: "success",
  "At Risk": "warning",
};

function formatHours(hours: number) {
  return `${hours} h`;
}

function SegmentedBar({ row }: { row: LearningRow }) {
  const ticks = Array.from({ length: row.segments + 1 }, (_, i) => (i / row.segments) * 100);
  return (
    <div className="fb-v2-intern-learning-row">
      <div className="fb-v2-intern-learning-head">
        <span>{row.label}</span>
        <span className="fb-v2-intern-learning-total">{row.total}</span>
      </div>
      <div
        className="fb-v2-intern-bar"
        role="progressbar"
        aria-label={row.label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={row.percent}
        aria-valuetext={`${row.caption}, ${row.done}`}
      >
        <div className="fb-v2-intern-bar-fill" style={{ width: `${row.percent}%` }} />
        {ticks.map((left) => (
          <span key={left} className="fb-v2-intern-bar-tick" style={{ left: `${left}%` }} />
        ))}
      </div>
      <div className="fb-v2-intern-learning-foot" aria-hidden="true">
        <span className="fb-v2-intern-learning-caption" style={{ left: `${row.percent}%` }}>
          {row.caption}
        </span>
        <span className="fb-v2-intern-learning-done">{row.done}</span>
      </div>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="fb-v2-intern" aria-busy="true" aria-label="Loading your dashboard">
      <div className="fb-v2-intern-kpis">
        {kpis.map((kpi) => (
          <div key={kpi.label} className="fb-v2-intern-kpi fb-v2-intern-skeleton animate-pulse" />
        ))}
      </div>
      <div className="fb-v2-intern-skeleton fb-v2-intern-skeleton-block animate-pulse" />
      <div className="fb-v2-intern-skeleton fb-v2-intern-skeleton-block animate-pulse" />
    </div>
  );
}

function EmptyState() {
  return (
    <div className="fb-v2-intern fb-v2-intern-empty">
      <h2 className="fb-v2-intern-empty-title">Welcome to your dashboard</h2>
      <p>
        Your tasks, learning progress and deadlines will appear here once they are assigned. Check
        back soon.
      </p>
    </div>
  );
}

export function InternDashboardScreen({
  state = "dashboard",
}: {
  state?: "dashboard" | "loading" | "empty";
}) {
  if (state === "loading") return <LoadingState />;
  if (state === "empty") return <EmptyState />;

  const totalHours = tasks.reduce((sum, task) => sum + task.hours, 0);

  return (
    <div className="fb-v2-intern">
      <div className="fb-v2-intern-kpis">
        {kpis.map((kpi) => (
          <article key={kpi.label} className="fb-v2-intern-kpi">
            <p className="fb-v2-intern-kpi-value">{kpi.value}</p>
            <h2 className="fb-v2-intern-kpi-label">{kpi.label}</h2>
          </article>
        ))}
      </div>

      <section aria-labelledby="intern-tasks-title">
        <h2 id="intern-tasks-title" className="fb-v2-intern-title">
          My Tasks and Time
        </h2>
        <div className="fb-v2-intern-box fb-v2-intern-table-scroll">
          <table className="fb-v2-intern-table">
            <thead>
              <tr>
                <th scope="col">Task</th>
                <th scope="col">Project</th>
                <th scope="col">Time Spent</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((task) => (
                <tr key={task.title}>
                  <td>{task.title}</td>
                  <td>{task.project}</td>
                  <td>{formatHours(task.hours)}</td>
                  <td>
                    <span className="fb-v2-intern-status" data-tone={statusTone[task.status]}>
                      {task.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Total Hours:</th>
                <td />
                <td>{formatHours(totalHours)}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      </section>

      <section aria-labelledby="intern-learning-title">
        <h2 id="intern-learning-title" className="fb-v2-intern-title">
          Learning Progress
        </h2>
        <div className="fb-v2-intern-box fb-v2-intern-learning">
          {learning.map((row) => (
            <SegmentedBar key={row.label} row={row} />
          ))}
        </div>
      </section>

      <div className="fb-v2-intern-bottom">
        <section aria-labelledby="intern-deadlines-title">
          <h2 id="intern-deadlines-title" className="fb-v2-intern-title">
            Upcoming Deadlines
          </h2>
          <ul className="fb-v2-intern-box fb-v2-intern-list">
            {deadlines.map((deadline) => (
              <li key={deadline.title} className="fb-v2-intern-deadline">
                <span
                  className="fb-v2-intern-dot"
                  data-urgent={deadline.urgent ? "" : undefined}
                  aria-hidden="true"
                />
                <span className="fb-v2-intern-deadline-text">
                  <span>{deadline.title}</span>
                  <span className="fb-v2-intern-subtle">{deadline.date}</span>
                </span>
                <span className="fb-v2-intern-pill" data-urgent={deadline.urgent ? "" : undefined}>
                  {deadline.dueIn}
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="intern-todos-title">
          <h2 id="intern-todos-title" className="fb-v2-intern-title">
            To-dos from My Calendar
          </h2>
          <ul className="fb-v2-intern-box fb-v2-intern-list">
            {todos.map((todo) => (
              <li key={todo.title}>
                <label className="fb-v2-intern-todo">
                  <input type="checkbox" className="fb-v2-intern-check" />
                  <span>{todo.title}</span>
                  <span className="fb-v2-intern-subtle">{todo.time}</span>
                </label>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
