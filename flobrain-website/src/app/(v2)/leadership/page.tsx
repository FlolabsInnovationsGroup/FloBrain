import type { Metadata } from "next";
import MetricCard from "@/components/v2/MetricCard";
import TeamOverview, { type Team } from "@/components/v2/TeamOverview";
import InternOverview, { type Intern } from "@/components/v2/InternOverview";
import DeadlinesMilestones, { type Milestone } from "@/components/v2/DeadlinesMilestones";

export const metadata: Metadata = {
  title: "Leaderboard",
};

const TEAMS: Team[] = [
  { id: 1, name: "Platform", lead: "Aisha Patel", members: 6, progress: 82, status: "On track" },
  { id: 2, name: "AI Research", lead: "Marco Silva", members: 5, progress: 68, status: "At risk" },
  { id: 3, name: "Product", lead: "Lina Chen", members: 4, progress: 91, status: "On track" },
  { id: 4, name: "Growth", lead: "James Okoro", members: 3, progress: 54, status: "Blocked" },
];

const INTERNS: Intern[] = [
  { id: 1, name: "Sofia Ramirez", team: "Platform", tasks: 18, progress: 96, status: "Active" },
  { id: 2, name: "Ethan Brooks", team: "AI Research", tasks: 15, progress: 92, status: "Active" },
  { id: 3, name: "Priya Nandakumar", team: "Product", tasks: 14, progress: 89, status: "Active" },
  { id: 4, name: "Daniel Kim", team: "Platform", tasks: 12, progress: 84, status: "Active" },
  { id: 5, name: "Hannah Wright", team: "Growth", tasks: 9, progress: 73, status: "Away" },
  { id: 6, name: "Noah Fischer", team: "AI Research", tasks: 10, progress: 78, status: "Active" },
];

const MILESTONES: Milestone[] = [
  {
    id: 1,
    projectName: "Onboarding flow v2",
    type: "Milestone",
    team: "Platform",
    targetDate: "Dec 08, 2026",
  },
  {
    id: 2,
    projectName: "Model eval report",
    type: "Deadline",
    team: "AI Research",
    targetDate: "Dec 06, 2026",
  },
  {
    id: 3,
    projectName: "Sprint demo",
    type: "Milestone",
    team: "Product",
    targetDate: "Dec 10, 2026",
  },
  {
    id: 4,
    projectName: "Analytics dashboard",
    type: "Deadline",
    team: "Growth",
    targetDate: "Dec 05, 2026",
  },
  {
    id: 5,
    projectName: "API integration handoff",
    type: "Deadline",
    team: "Platform",
    targetDate: "Dec 12, 2026",
  },
];

const METRICS = [
  { label: "Total Interns", value: 24 },
  { label: "Active Projects", value: 8 },
  { label: "Tasks Completed This Week", value: 47 },
  { label: "Pending Tasks", value: 19 },
  { label: "Project Blockers", value: 3 },
];

export default function LeadershipIndexPage() {
  return (
    <div className="fb-v2-dashboard space-y-5">
      {/* Metric boxes */}
      <div className="fb-v2-metrics">
        {METRICS.map((metric) => (
          <MetricCard key={metric.label} label={metric.label} value={metric.value} />
        ))}
      </div>

      {/* Tables (default leaderboard view: stacked/column layout) */}
      <div className="space-y-5">
        <DeadlinesMilestones milestones={MILESTONES} showViewAll />
        <TeamOverview teams={TEAMS} showViewAll />
        <InternOverview interns={INTERNS} showViewAll />
      </div>
    </div>
  );
}
