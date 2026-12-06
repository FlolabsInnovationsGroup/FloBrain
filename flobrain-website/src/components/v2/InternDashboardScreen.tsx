type DashboardTask = {
  title: string;
  project: string;
  due: string;
  status: "In Progress" | "To Do" | "Completed";
};

const tasks: DashboardTask[] = [
  {
    title: "Complete assigned masterclass",
    project: "Learning",
    due: "Today",
    status: "In Progress",
  },
  {
    title: "Review project requirements",
    project: "FloBrain",
    due: "Tomorrow",
    status: "To Do",
  },
  {
    title: "Submit weekly progress update",
    project: "Internship",
    due: "Dec 8",
    status: "To Do",
  },
];

const deadlines = [
  { title: "Masterclass completion", date: "Today" },
  { title: "Weekly progress update", date: "Dec 8" },
  { title: "Project task submission", date: "Dec 10" },
];

const todos = [
  "Review my assigned tasks",
  "Continue the current masterclass",
  "Update task progress",
];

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
      <p className="mt-3 text-3xl font-semibold text-white">{value}</p>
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
  action?: string;
}) {
  return (
    <section className="rounded-xl border border-white/10 bg-[#17191f] p-5">
      <div className="mb-5 flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-white">{title}</h2>
        {action && (
          <span className="cursor-pointer text-sm text-blue-400">{action}</span>
        )}
      </div>
      {children}
    </section>
  );
}

function StatusLabel({ status }: { status: DashboardTask["status"] }) {
  const styles = {
    "In Progress": "bg-blue-500/10 text-blue-400",
    "To Do": "bg-yellow-500/10 text-yellow-400",
    Completed: "bg-green-500/10 text-green-400",
  };

  return (
    <span className={`rounded-full px-3 py-1 text-xs ${styles[status]}`}>
      {status}
    </span>
  );
}

export function InternDashboardScreen({
  state = "dashboard",
}: {
  state?: "dashboard" | "loading" | "empty";
}) {
  if (state === "loading") {
    return (
      <main className="min-h-full w-full space-y-6 bg-[#101116] p-5 text-white md:p-7">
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

  return (
    <main className="min-h-screen space-y-6 bg-[#101116] p-5 text-white md:p-7">
      <header>
        <p className="text-sm text-gray-400">Your personal workspace</p>
        <h1 className="mt-1 text-2xl font-semibold">Intern Dashboard</h1>
        <p className="mt-2 text-sm text-gray-400">
          Keep track of your tasks, learning progress and time.
        </p>
      </header>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Hours Completed"
          value="0 / 500"
          detail="Your internship hours"
        />
        <MetricCard
          label="Masterclasses Assigned"
          value="0"
          detail="Your learning assignments"
        />
        <MetricCard
          label="Tasks This Week"
          value="3"
          detail="Tasks assigned this week"
        />
        <MetricCard
          label="Tasks In Progress"
          value="1"
          detail="Tasks currently being worked on"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Section title="My Tasks" action="View all">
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
                  {tasks.map((task) => (
                    <tr
                      key={task.title}
                      className="border-b border-white/5 last:border-0"
                    >
                      <td className="py-4 pr-3 text-gray-200">{task.title}</td>
                      <td className="py-4 pr-3 text-gray-400">
                        {task.project}
                      </td>
                      <td className="py-4 pr-3 text-gray-400">{task.due}</td>
                      <td className="py-4">
                        <StatusLabel status={task.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>

          <Section title="Learning Progress">
            <div className="space-y-4">
              <div className="flex items-center justify-between text-sm">
                <span className="text-gray-300">Overall progress</span>
                <span className="text-gray-400">0%</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-white/10">
                <div className="h-full w-0 rounded-full bg-blue-500" />
              </div>
              <p className="text-xs text-gray-500">
                Your learning progress will update as you complete masterclasses.
              </p>
            </div>
          </Section>

          <Section title="My Team">
            <div className="py-5 text-center">
              <p className="text-sm text-gray-400">
                Your team information will appear here when you are assigned
                to a team.
              </p>
            </div>
          </Section>
        </div>

        <div className="space-y-6">
          <Section title="Upcoming Deadlines" action="View all">
            <div className="space-y-4">
              {deadlines.map((deadline) => (
                <div
                  key={deadline.title}
                  className="flex items-center justify-between gap-3"
                >
                  <p className="text-sm text-gray-300">{deadline.title}</p>
                  <span className="shrink-0 text-xs text-gray-500">
                    {deadline.date}
                  </span>
                </div>
              ))}
            </div>
          </Section>

          <Section title="To-Dos">
            <div className="space-y-4">
              {todos.map((todo) => (
                <label
                  key={todo}
                  className="flex items-start gap-3 text-sm text-gray-300"
                >
                  <input
                    type="checkbox"
                    className="mt-0.5 accent-blue-500"
                  />
                  <span>{todo}</span>
                </label>
              ))}
            </div>
          </Section>

          <Section title="Blockers">
            <p className="text-sm text-gray-400">
              No blockers to display.
            </p>
          </Section>

          <Section title="Calendar To-Dos">
            <p className="text-sm text-gray-400">
              Your upcoming calendar items will appear here.
            </p>
          </Section>

          <Section title="My Time">
            <p className="text-2xl font-semibold text-white">00:00:00</p>
            <p className="mt-2 text-xs text-gray-500">
              Time tracked for your internship
            </p>
          </Section>
        </div>
      </div>
    </main>
  );
}