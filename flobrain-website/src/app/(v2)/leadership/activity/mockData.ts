import type { ActivityLogApi, ActivityType, ActivityUserRole } from "./types";

/**
 * Mock activity records in the backend response shape. Replace with the
 * `GET /api/activity/` response once the endpoint exists (see `api.ts`).
 */

type MockTeam = { id: string; name: string };
type MockProject = { id: string; name: string; teamId: string };
type MockUser = { id: string; name: string; role: ActivityUserRole; teamId: string };

const TEAMS: readonly MockTeam[] = [
  { id: "team-design", name: "Design Team" },
  { id: "team-frontend", name: "Flo-Brain front end" },
  { id: "team-backend", name: "Flo-Brain backend" },
  { id: "team-ai", name: "AI & Robotics Team" },
];

const PROJECTS: readonly MockProject[] = [
  { id: "project-flohealth", name: "Flohealth", teamId: "team-design" },
  { id: "project-dashboard", name: "FloBrain Dashboard", teamId: "team-frontend" },
  { id: "project-assistant", name: "AI Assistant", teamId: "team-backend" },
  { id: "project-automation", name: "Automation Platform", teamId: "team-ai" },
];

const USERS: readonly MockUser[] = [
  { id: "user-ceren", name: "Ceren Genc", role: "Team Lead", teamId: "team-design" },
  { id: "user-diogo", name: "Diogo Sela", role: "Intern", teamId: "team-design" },
  { id: "user-claudia", name: "Claudia", role: "Intern", teamId: "team-frontend" },
  { id: "user-chilo", name: "Chilo", role: "Intern", teamId: "team-backend" },
  { id: "user-maya", name: "Maya Patel", role: "Intern", teamId: "team-ai" },
  { id: "user-daniel", name: "Daniel Kim", role: "Team Lead", teamId: "team-backend" },
  { id: "user-lucas", name: "Lucas Silva", role: "Intern", teamId: "team-frontend" },
  { id: "user-amara", name: "Amara Okafor", role: "Manager", teamId: "team-ai" },
];

const TASKS = [
  "Wireframe onboarding",
  "Fix login redirect",
  "Write API docs",
  "Sprint planning",
  "Review pull request",
  "Design system audit",
];

/** Activity type, user index and length in minutes for each generated record. */
const PATTERN: ReadonlyArray<[ActivityType, number, number]> = [
  ["Created Project", 0, 16],
  ["Created Task", 1, 12],
  ["Joined Meeting", 2, 45],
  ["Logged Time", 3, 90],
  ["Completed Task", 1, 32],
  ["Updated Project", 0, 8],
  ["Updated Task", 4, 21],
  ["Created Team", 5, 10],
  ["Updated Team", 7, 14],
  ["Completed Task", 6, 55],
  ["Logged Time", 2, 120],
  ["Created Task", 3, 6],
];

function describe(type: ActivityType, project: MockProject, team: MockTeam, task: string): string {
  switch (type) {
    case "Created Project":
    case "Updated Project":
      return `${type} "${project.name}"`;
    case "Created Task":
    case "Updated Task":
    case "Completed Task":
      return `${type} "${task}" in ${project.name}`;
    case "Created Team":
    case "Updated Team":
      return `${type} "${team.name}"`;
    case "Joined Meeting":
      return `Joined ${team.name} stand-up`;
    case "Logged Time":
      return `Logged time on "${task}"`;
  }
}

/** Records per day, newest day first. The first entry is "today". */
const RECORDS_PER_DAY = [8, 6, 7, 5, 6, 4, 7, 7];

/**
 * Builds 50 records, the first 8 on the same day as `now`, newest first.
 * Pass a fixed date for deterministic tests.
 */
export function createMockActivityLogs(now: Date): ActivityLogApi[] {
  const logs: ActivityLogApi[] = [];
  let index = 0;

  RECORDS_PER_DAY.forEach((count, dayOffset) => {
    for (let slot = 0; slot < count; slot += 1) {
      const [type, userIndex, minutes] = PATTERN[index % PATTERN.length];
      const user = USERS[(userIndex + Math.floor(index / PATTERN.length)) % USERS.length];
      const team = TEAMS.find((t) => t.id === user.teamId) ?? TEAMS[0];
      const project = PROJECTS.find((p) => p.teamId === team.id) ?? PROJECTS[0];
      const task = TASKS[index % TASKS.length];

      // Spread a day's records from 8:15 AM onwards, newest first.
      const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - dayOffset);
      start.setHours(8, 15 + (count - 1 - slot) * 47 + (index % 5) * 3, 0, 0);
      const end = new Date(start.getTime() + minutes * 60_000);

      logs.push({
        id: `activity-${index + 1}`,
        user_id: user.id,
        user_name: user.name,
        user_role: user.role,
        activity_type: type,
        description: describe(type, project, team, task),
        project_id: type === "Created Team" || type === "Updated Team" ? null : project.id,
        project_name: type === "Created Team" || type === "Updated Team" ? null : project.name,
        team_id: team.id,
        team_name: team.name,
        started_at: start.toISOString(),
        ended_at: end.toISOString(),
        duration_minutes: null,
        created_at: end.toISOString(),
      });
      index += 1;
    }
  });

  return logs;
}
