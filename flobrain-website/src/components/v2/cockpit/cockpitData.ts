/**
 * Member Cockpit data. There is no Cockpit API yet, so the numbers are mock data
 * shaped like the records the spec expects (Time entries by category, Tasks with
 * a dueDate, teams with a lead). Dates are built relative to "now" so the
 * deadline chips stay meaningful.
 */

const DAY = 24 * 60 * 60 * 1000;

export type CockpitState = "default" | "empty" | "loading";

export type HoursByCategory = { onboarding: number; masterclasses: number; projects: number };

export type CockpitTask = {
  id: string;
  title: string;
  project: string;
  status: "todo" | "in_progress" | "overdue" | "done";
  dueDate: string;
};

export type CockpitTeam = {
  id: string;
  name: string;
  project: string;
  members: number;
  primary?: boolean;
  roomId?: string;
};

export type CockpitData = {
  startedOn: string;
  hours: HoursByCategory;
  hoursThisWeek: number;
  weekly: { completed: number; target: number | null; lastWeek: number | null };
  tasks: CockpitTask[];
  lead: { name: string; role: string } | null;
  teams: CockpitTeam[];
};

export function cockpitStateFrom(value: string | string[] | undefined): CockpitState {
  return value === "empty" || value === "loading" ? value : "default";
}

function isoDaysFrom(now: Date, days: number): string {
  const date = new Date(now.getTime() + days * DAY);
  date.setHours(17, 0, 0, 0);
  return date.toISOString();
}

export function mockCockpitData(state: CockpitState, now: Date = new Date()): CockpitData {
  if (state === "empty") {
    return {
      startedOn: now.toISOString(),
      hours: { onboarding: 0, masterclasses: 0, projects: 0 },
      hoursThisWeek: 0,
      weekly: { completed: 0, target: null, lastWeek: null },
      tasks: [],
      lead: null,
      teams: [],
    };
  }
  return {
    startedOn: "2026-09-07T09:00:00.000Z",
    hours: { onboarding: 24, masterclasses: 36, projects: 128 },
    hoursThisWeek: 31,
    weekly: { completed: 7, target: 10, lastWeek: 9 },
    tasks: [
      {
        id: "t1",
        title: "Finalise onboarding checklist screens",
        project: "FloBrain V2 · Product Design",
        status: "in_progress",
        dueDate: isoDaysFrom(now, -4),
      },
      {
        id: "t2",
        title: "Write up usability test notes for Tasks",
        project: "FloBrain V2 · Product Design",
        status: "in_progress",
        dueDate: isoDaysFrom(now, 0),
      },
      {
        id: "t3",
        title: "Masterclass 4 reflection",
        project: "Masterclasses",
        status: "todo",
        dueDate: isoDaysFrom(now, 1),
      },
      {
        id: "t4",
        title: "Interview synthesis, round 2",
        project: "FloHealth Buddy · UX Research",
        status: "todo",
        dueDate: isoDaysFrom(now, 3),
      },
      {
        id: "t5",
        title: "Component audit for Calendar",
        project: "FloBrain V2 · Product Design",
        status: "todo",
        dueDate: isoDaysFrom(now, 5),
      },
      {
        id: "t6",
        title: "Prepare demo notes",
        project: "FloBrain V2 · Product Design",
        status: "todo",
        dueDate: isoDaysFrom(now, 8),
      },
      {
        id: "t7",
        title: "Review accessibility checklist",
        project: "FloBrain V2 · Product Design",
        status: "todo",
        dueDate: isoDaysFrom(now, 10),
      },
      {
        id: "t8",
        title: "Draft research plan",
        project: "FloHealth Buddy · UX Research",
        status: "todo",
        dueDate: isoDaysFrom(now, 12),
      },
      {
        id: "t9",
        title: "Set up design file",
        project: "FloBrain V2 · Product Design",
        status: "done",
        dueDate: isoDaysFrom(now, -9),
      },
    ],
    lead: { name: "Jordan Reyes", role: "Lead, Product Design" },
    teams: [
      {
        id: "product-design",
        name: "Product Design",
        project: "FloBrain V2",
        members: 6,
        primary: true,
        roomId: "product-design-team",
      },
      { id: "ux-research", name: "UX Research", project: "FloHealth Buddy", members: 4 },
    ],
  };
}

function startOfDay(date: Date): number {
  const copy = new Date(date);
  copy.setHours(0, 0, 0, 0);
  return copy.getTime();
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** "26 Nov". Built by hand because some locales print "Sept". */
export function shortDate(date: Date): string {
  return `${date.getDate()} ${MONTHS[date.getMonth()]}`;
}

/** "Mon 30 Nov" */
export function weekdayDate(date: Date): string {
  return `${WEEKDAYS[date.getDay()]} ${shortDate(date)}`;
}

export type DeadlineChip = { kind: "overdue" | "today" | "upcoming"; label: string };

/** "Overdue · 26 Nov", "Due today", or "Mon 30 Nov". */
export function deadlineChip(
  task: Pick<CockpitTask, "dueDate" | "status">,
  now: Date = new Date()
): DeadlineChip {
  const due = new Date(task.dueDate);
  const diff = startOfDay(due) - startOfDay(now);
  if (task.status === "overdue" || diff < 0) {
    return { kind: "overdue", label: `Overdue · ${shortDate(due)}` };
  }
  if (diff === 0) return { kind: "today", label: "Due today" };
  return { kind: "upcoming", label: weekdayDate(due) };
}

const STATUS_LABEL: Record<CockpitTask["status"], string> = {
  todo: "To do",
  in_progress: "In progress",
  overdue: "Overdue",
  done: "Done",
};

export function taskStatusLabel(status: CockpitTask["status"]): string {
  return STATUS_LABEL[status];
}

/** "Current" = To do, In progress or Overdue, soonest deadline first, five at most. */
export function currentTasks(
  tasks: CockpitTask[],
  limit = 5
): { shown: CockpitTask[]; open: number } {
  const open = tasks
    .filter((task) => task.status !== "done")
    .sort((a, b) => new Date(a.dueDate).getTime() - new Date(b.dueDate).getTime());
  return { shown: open.slice(0, limit), open: open.length };
}

export function hoursSummary(hours: HoursByCategory) {
  const total = hours.onboarding + hours.masterclasses + hours.projects;
  const pct = (value: number) => (total === 0 ? 0 : Math.round((value / total) * 100));
  return {
    total,
    parts: [
      {
        key: "onboarding",
        label: "Onboarding",
        hours: hours.onboarding,
        percent: pct(hours.onboarding),
      },
      {
        key: "masterclasses",
        label: "Masterclasses",
        hours: hours.masterclasses,
        percent: pct(hours.masterclasses),
      },
      { key: "projects", label: "Projects", hours: hours.projects, percent: pct(hours.projects) },
    ] as const,
  };
}

/** Monday to Sunday of the week that holds `now`, e.g. "Mon 30 Nov to Sun 6 Dec". */
export function weekRange(now: Date = new Date()): string {
  const monday = new Date(startOfDay(now));
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7));
  const sunday = new Date(monday);
  sunday.setDate(monday.getDate() + 6);
  return `${weekdayDate(monday)} to ${weekdayDate(sunday)}`;
}

export function internshipWeek(startedOn: string, now: Date = new Date()): number {
  const days = Math.floor((startOfDay(now) - startOfDay(new Date(startedOn))) / DAY);
  return Math.max(1, Math.floor(days / 7) + 1);
}

export function greetingFor(now: Date = new Date()): string {
  const hour = now.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function formatStartDate(iso: string): string {
  const date = new Date(iso);
  return `${shortDate(date)} ${date.getFullYear()}`;
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}
