// Demo data for the Team Activity log until GET /api/activity/ exists (see flobrain-v2-ui skill §7).

export type ActivityRole = "Team Lead" | "Intern";

export type ActivityLog = {
  id: number;
  /** ISO date (yyyy-mm-dd). */
  date: string;
  user: string;
  role: ActivityRole;
  team: string;
  project: string;
  activityType: string;
  details: string;
  /** 24h clock, hh:mm:ss. */
  startTime: string;
  endTime: string;
  minutes: number;
};

const PEOPLE: readonly { user: string; role: ActivityRole; team: string }[] = [
  { user: "Ceren Genc", role: "Team Lead", team: "Product" },
  { user: "Diogo Sela", role: "Intern", team: "Product" },
  { user: "Claudia", role: "Intern", team: "Design" },
  { user: "Chilo", role: "Intern", team: "Engineering" },
];

const ENTRIES: readonly { activityType: string; details: string; project: string }[] = [
  { activityType: "Research", details: "Started Research Endurance", project: "Flohealth" },
  { activityType: "Workflow", details: "Created new Endurance Flow", project: "Flohealth" },
  { activityType: "Project", details: "Created Project", project: "Flohealth" },
  { activityType: "Task", details: "Completed onboarding task", project: "FloBrain" },
  { activityType: "Review", details: "Reviewed sprint board", project: "FloBrain" },
];

const DATES = ["2026-05-29", "2026-05-28", "2026-05-27", "2026-05-26", "2026-05-25"] as const;

function clock(totalSeconds: number) {
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = totalSeconds % 60;
  return [h, m, s].map((part) => String(part).padStart(2, "0")).join(":");
}

export const ACTIVITY_LOGS: readonly ActivityLog[] = Array.from({ length: 50 }, (_, index) => {
  const person = PEOPLE[index % PEOPLE.length];
  const entry = ENTRIES[index % ENTRIES.length];
  const minutes = index === 0 ? 54 : 24 + ((index * 7) % 40);
  const start = 9 * 3600 + 24 + (index % 10) * 1800;
  return {
    id: index + 1,
    date: DATES[Math.floor(index / 10)],
    user: person.user,
    role: person.role,
    team: person.team,
    project: entry.project,
    activityType: entry.activityType,
    details: entry.details,
    startTime: clock(start),
    endTime: clock(start + minutes * 60),
    minutes,
  };
});
