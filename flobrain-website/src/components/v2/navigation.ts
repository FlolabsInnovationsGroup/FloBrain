export type V2NavItem = {
  label: string;
  href: string;
  /** Stacked lines, matching the narrow menu in the shell design. */
  lines?: readonly string[];
  /** Brighter label, as drawn for CHAT AI. */
  emphasis?: boolean;
};

/** Left sidebar (global V2 navigation). Labels match the shell tool bar. */
export const SIDEBAR_NAV_ITEMS: readonly V2NavItem[] = [
  { label: "LEAD CONTROLS", lines: ["LEAD", "CONTROLS"], href: "/leadership/dashboard" },
  { label: "INTERN DASHBOARD", lines: ["INTERN", "DASHBOARD"], href: "/intern-dashboard" },
  { label: "TASKS", href: "/tasks" },
  { label: "FLO-DOCS", href: "/docs" },
  { label: "CALENDAR", href: "/calendar" },
  { label: "FLO-TIMER", href: "/time" },
  { label: "FLO-CHAT", href: "/chats" },
  { label: "FLO-MEETINGS", href: "/meetings" },
  { label: "FLO-VAULT", href: "/vault" },
  { label: "CHAT AI", href: "/ai-buddies", emphasis: true },
  { label: "LEADERBOARD", href: "/leaderboard" },
  { label: "MASTER-CLASSES", href: "/masterclass" },
];

/** Folder tabs inside the Lead Controls panel. The dashboard is reached via LEAD CONTROLS. */
export const LEADERSHIP_NAV_ITEMS: readonly V2NavItem[] = [
  { label: "INTERNS", href: "/leadership/interns" },
  { label: "TEAMS", href: "/leadership/teams" },
  { label: "PROJECTS", href: "/leadership/projects" },
  { label: "TASKS", href: "/leadership/tasks" },
  { label: "SCORECARD", href: "/leadership/scorecard" },
  { label: "TEAM ACTIVITY", href: "/leadership/activity" },
];

export const CREATE_ACTION_ITEMS: readonly V2NavItem[] = [
  { label: "Create Team", href: "/leadership/teams/new" },
  { label: "Create Project", href: "/leadership/projects/new" },
  { label: "Create Task", href: "/leadership/tasks/new" },
];

export function isPathActive(href: string, pathname: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function isSidebarNavActive(href: string, pathname: string): boolean {
  // Lead Controls enters at /leadership/dashboard, but the rest of the section stays selected.
  if (href === "/leadership/dashboard") return isLeadershipSection(pathname);
  return isPathActive(href, pathname);
}

/** Dashboard is only its own route, so nested pages do not keep it selected. */
export function isLeadershipNavActive(href: string, pathname: string): boolean {
  if (href === "/leadership/dashboard") return pathname === "/leadership/dashboard";
  return isPathActive(href, pathname);
}

export function isLeadershipSection(pathname: string): boolean {
  return isPathActive("/leadership", pathname);
}

/** True for any route that uses the FloBrain V2 shell (no V1 navbar/footer). */
export function isV2ShellRoute(pathname: string): boolean {
  if (isLeadershipSection(pathname)) return true;
  if (isPathActive("/my-profile", pathname)) return true;
  if (isPathActive("/team-directory", pathname)) return true;
  return SIDEBAR_NAV_ITEMS.some((item) => isPathActive(item.href, pathname));
}

/** Only the leadership dashboard shows the search field; Teams and Interns have their own filtering. */
export function showLeadershipSearch(pathname: string): boolean {
  return pathname === "/leadership/dashboard";
}

/** Title shown on the workspace tab above the center panel. */
export function workspaceTabLabel(pathname: string): string {
  if (isLeadershipSection(pathname)) return "Leadership";
  if (pathname === "/my-profile/status-rules") return "Status rules";
  if (isPathActive("/my-profile", pathname)) return "My Profile";
  if (isPathActive("/team-directory", pathname)) return "Team Directory";
  if (isPathActive("/tasks", pathname)) return "My Tasks";
  if (isPathActive("/masterclass", pathname)) return "Masterclass";
  // Tab name from the "intern ai chat" frame.
  if (isPathActive("/ai-buddies", pathname)) return "Intern Chat.ai";
  const item = SIDEBAR_NAV_ITEMS.find((nav) => isPathActive(nav.href, pathname));
  if (!item) return "FloBrain";
  return item.label
    .toLowerCase()
    .replace(/(^|[\s-])(\w)/g, (_, sep: string, ch: string) => `${sep}${ch.toUpperCase()}`);
}
