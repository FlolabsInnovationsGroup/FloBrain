import type { Team } from "@/components/v2/TeamOverview";
import type { Intern } from "@/components/v2/InternOverview";
import type { Milestone } from "@/components/v2/DeadlinesMilestones";
import type { DashboardMetric, DashboardTask } from "@/components/v2/dashboardMockData";
import { formatIsoDate } from "@/lib/v2-api";
import type { LeadershipSummaryApi, SourcedCount, TeamHealthApi } from "@/lib/api/leadership";

const TEAM_STATUS: Record<TeamHealthApi, Team["status"]> = {
  on_track: "On track",
  at_risk: "At risk",
  blocked: "Blocked",
};

/** "FloBrain 3 · Notion 2" — only when Notion is connected, so FloBrain-only setups stay clean. */
export function sourcesHint(count: SourcedCount, notionEnabled: boolean): string | undefined {
  if (!notionEnabled) return undefined;
  return `FloBrain ${count.sources.flobrain} · Notion ${count.sources.notion}`;
}

export function summaryMetrics(summary: LeadershipSummaryApi): DashboardMetric[] {
  const notion = summary.notion.enabled;
  return [
    {
      label: "Total Interns",
      value: summary.total_interns.total,
      hint: sourcesHint(summary.total_interns, notion),
    },
    { label: "Active Projects", value: summary.active_projects },
    {
      label: "Tasks Completed This Week",
      value: summary.tasks_completed_this_week.total,
      hint: sourcesHint(summary.tasks_completed_this_week, notion),
    },
    {
      label: "Pending Tasks",
      value: summary.pending_tasks.total,
      hint: sourcesHint(summary.pending_tasks, notion),
    },
    {
      label: "Project Blockers",
      value: summary.project_blockers.total,
      hint: sourcesHint(summary.project_blockers, notion),
    },
  ];
}

export function summaryTeams(summary: LeadershipSummaryApi): Team[] {
  return summary.teams.map((team) => ({
    id: team.id,
    name: team.name,
    lead: team.lead || "—",
    members: team.members,
    progress: team.progress,
    status: TEAM_STATUS[team.status] ?? "On track",
  }));
}

export function summaryInterns(summary: LeadershipSummaryApi): Intern[] {
  return summary.interns.map((intern, index) => ({
    id: index + 1,
    name: intern.name,
    team: intern.team,
    tasks: intern.tasks,
    progress: intern.progress,
    status: intern.status === "Active" ? "Active" : "Away",
  }));
}

export function summaryMilestones(summary: LeadershipSummaryApi): Milestone[] {
  return summary.milestones.map((item, index) => ({
    id: index + 1,
    projectName: item.milestone ? `${item.project_name} — ${item.milestone}` : item.project_name,
    type: item.type,
    team: item.team,
    targetDate: formatIsoDate(item.target_date),
  }));
}

export function summaryNewTasks(summary: LeadershipSummaryApi): DashboardTask[] {
  return summary.new_tasks.map((task) => ({
    id: `${task.source}-${task.id}`,
    name: task.title,
    project: task.project ?? task.team ?? "",
    source: task.source,
    status: task.blocked ? "blocked" : task.status,
  }));
}
